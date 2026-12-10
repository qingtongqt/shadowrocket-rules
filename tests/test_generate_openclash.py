import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("generator", ROOT / "scripts/generate_openclash.py")
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)


class ConversionTests(unittest.TestCase):
    def test_order_comments_sections_and_policies(self):
        source = "\ufeff[General]\r\nskip = yes\r\n[Rule]\r\n# 中文 PROXY\r\nDOMAIN,proxy.example,PROXY # keep\r\n\r\nDOMAIN-SUFFIX,blocked.test,REJECT\r\nFINAL,PROXY\r\n[Host]\r\nlocalhost = 127.0.0.1\r\n"
        self.assertEqual(generator.convert(source), '[YAML]\nrules!:\n  # 中文 PROXY\n  - "DOMAIN,proxy.example,Residential" # keep\n\n  - "DOMAIN-SUFFIX,blocked.test,REJECT"\n  - "MATCH,Residential"\n')

    def test_no_resolve_only_for_direct_and_no_duplicates(self):
        for kind, value in [("IP-CIDR", "10.0.0.0/8"), ("IP-CIDR6", "fc00::/7"), ("GEOIP", "CN")]:
            for suffix in ["", ",no-resolve"]:
                result = generator.convert(f"[Rule]\n{kind},{value},DIRECT{suffix}\nFINAL,PROXY\n")
                self.assertIn(f'{kind},{value},DIRECT,no-resolve"', result)
                self.assertEqual(result.count("no-resolve"), 1)
            result = generator.convert(f"[Rule]\n{kind},{value},PROXY\nFINAL,DIRECT\n")
            self.assertNotIn("no-resolve", result)
            self.assertIn('"MATCH,DIRECT"', result)

    def test_invalid_source_fails_closed(self):
        for source in ["", "[Rule]\n", "[Rule]\nFINAL,PROXY\nDOMAIN,a,DIRECT", "[Rule]\nFINAL,PROXY\n[Rule]\nFINAL,PROXY", "[Rule]\nURL-REGEX,x,PROXY\nFINAL,PROXY", "[Rule]\nDOMAIN,x,UNKNOWN\nFINAL,PROXY", "[Rule]\nIP-CIDR,::1/128,DIRECT\nFINAL,PROXY", "[Rule]\nGEOIP,CN,DIRECT,unknown\nFINAL,PROXY"]:
            with self.subTest(source=source), self.assertRaises(ValueError):
                generator.convert(source)

    def test_real_source_preserves_every_rule_and_comment(self):
        source = generator.SOURCE.read_text(encoding="utf-8")
        section = source.split("[Rule]\n", 1)[1].split("[Host]", 1)[0]
        generated = generator.convert(source)
        import json
        actual = [json.loads(line[4:]) for line in generated.splitlines() if line.startswith("  - ")]
        expected = []
        for line in section.splitlines():
            if not line or line.startswith("#"):
                continue
            fields = line.split(",")
            index = 1 if fields[0] == "FINAL" else 2
            if fields[index] == "PROXY":
                fields[index] = "Residential"
            if fields[0] == "FINAL":
                fields[0] = "MATCH"
            elif fields[0] in generator.IP_TYPES and fields[2] == "DIRECT" and len(fields) == 3:
                fields.append("no-resolve")
            expected.append(",".join(fields))
        self.assertEqual(actual, expected)
        self.assertEqual([line[2:] for line in generated.splitlines() if line.startswith("  #")],
                         [line for line in section.splitlines() if line.startswith("#")])
        self.assertEqual(actual[-1], "MATCH,Residential")


if __name__ == "__main__":
    unittest.main()
