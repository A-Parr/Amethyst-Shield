import tempfile
import unittest
from pathlib import Path
from storage import Cases
from policy import GUIDANCE, valid_reason, parse_id

class Tests(unittest.TestCase):
    def test_cases(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"db.sqlite3"
            c=Cases(path)
            number=c.start(1,2,3,"mute","rule violation",10)
            self.assertEqual(c.get(1,number)["status"],"pending")
            c.finish(number,"completed")
            c.db.close()
            c=Cases(path)
            self.assertEqual(c.get(1,number)["duration"],10)
            self.assertEqual(c.get(1,number)["status"],"completed")
            self.assertIsNone(c.get(99,number))
            for _ in range(6):
                c.start(1,2,3,"warn","reason")
            self.assertEqual(len(c.history(1,2,1)),5)
            self.assertEqual(len(c.history(1,2,2)),2)
            c.db.close()
    def test_validation(self):
        self.assertFalse(valid_reason(" "))
        self.assertFalse(valid_reason("x"*251))
        self.assertTrue(valid_reason("rule violation"))
        self.assertEqual(parse_id("123456789012345678"),123456789012345678)
        for bad in ("@someone","-123","99999999999999999999","１２３４５６７８９０１２３４５６７８"):
            with self.assertRaises(ValueError):parse_id(bad)
        self.assertEqual(GUIDANCE["distress"][0],"Support, not punishment")

if __name__ == "__main__":
    unittest.main()
