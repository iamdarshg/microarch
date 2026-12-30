import unittest
from diff_pair_review import groups, generate, profile, BEGIN, END
class TestReview(unittest.TestCase):
    TEXT='(net "/02 DDR/DDR3_DQS0P") (net "/02 DDR/DDR3_DQS0N") (net "USB_DP") (net "USB_DN") (net "DSI_RESET_N") (net "PCIE_PERST_N") (net "DDR3_CS0N")'
    def test_exact_hierarchical(self):
        p=groups(self.TEXT); self.assertEqual(set(p),{"/02 DDR/DDR3_DQS0","USB_D"})
        self.assertEqual(set(p["/02 DDR/DDR3_DQS0"]),{"N","P"})
    def test_idempotent(self):
        p=groups(self.TEXT); r=generate("(version 1)\n",p)
        self.assertEqual(generate(r,p),r); self.assertEqual(r.count(BEGIN),1); self.assertEqual(r.count(END),1)
    def test_missing_polarity(self):
        p=groups('(net "USB_DP")'); self.assertEqual(set(p["USB_D"]),{"P"})
        self.assertNotIn("(rule ",generate("(version 1)",p))
    def test_severities(self):
        r=generate("(version 1)",groups(self.TEXT))
        self.assertEqual(r.count("(severity warning)"),2); self.assertNotIn("track_width",r); self.assertNotIn("clearance",r)
    def test_target_differences(self):
        self.assertEqual(profile("USB_D")["target_ohm"],90);self.assertEqual(profile("PCIE_TX")["target_ohm"],85);self.assertEqual(profile("PCIE_REFCLK")["target_ohm"],100)
if __name__=="__main__":unittest.main()
