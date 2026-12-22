import unittest

from password_validator import is_valid_password


class TestIsValidPassword(unittest.TestCase):
    def test_tc_01(self):
        # TC-01: "Abcdef123" - 基準案例（剛好 9 字元，含 A-Z、a-z、0-9）
        self.assertEqual(is_valid_password("Abcdef123"), True)

    def test_tc_02(self):
        # TC-02: "Abcdef12" - 僅長度改為 8（少於 9 字元）
        self.assertEqual(is_valid_password("Abcdef12"), False)

    def test_tc_03(self):
        # TC-03: "Abcdef1234" - 僅長度改為 10（多於 9 字元）
        self.assertEqual(is_valid_password("Abcdef1234"), True)

    def test_tc_04(self):
        # TC-04: "abcdef123" - 僅移除大寫字母 A-Z（維持 9 字元）
        self.assertEqual(is_valid_password("abcdef123"), False)

    def test_tc_05(self):
        # TC-05: "ABCDEF123" - 僅移除小寫字母 a-z（維持 9 字元）
        self.assertEqual(is_valid_password("ABCDEF123"), False)

    def test_tc_06(self):
        # TC-06: "Abcdefghi" - 僅移除數字 0-9（維持 9 字元）
        self.assertEqual(is_valid_password("Abcdefghi"), False)

    def test_tc_07(self):
        # TC-07: "Abcdef12!" - 僅將 1 個字元換成驚嘆號 !（計入長度，仍含三種必要字元）
        self.assertEqual(is_valid_password("Abcdef12!"), True)

    def test_tc_08(self):
        # TC-08: "Abcdef 12" - 僅將 1 個字元換成空白字元（計入長度，仍含三種必要字元）
        self.assertEqual(is_valid_password("Abcdef 12"), True)

    def test_tc_09(self):
        # TC-09: "Abcdefgh!" - 相較 TC-07，僅移除數字 0-9（含 ! 且滿 9 字元但缺數字）
        self.assertEqual(is_valid_password("Abcdefgh!"), False)

    def test_tc_10(self):
        # TC-10: "abcdef12!" - 相較 TC-07，僅移除大寫字母 A-Z（含 ! 且滿 9 字元但缺大寫）
        self.assertEqual(is_valid_password("abcdef12!"), False)

    def test_tc_11(self):
        # TC-11: "ABCDEF12!" - 相較 TC-07，僅移除小寫字母 a-z（含 ! 且滿 9 字元但缺小寫）
        self.assertEqual(is_valid_password("ABCDEF12!"), False)

    def test_tc_12(self):
        # TC-12: "Abcde12!" - 相較 TC-07，僅長度改為 8（含 ! 與三種必要字元但不足 9 字元）
        self.assertEqual(is_valid_password("Abcde12!"), False)


if __name__ == "__main__":
    unittest.main()
