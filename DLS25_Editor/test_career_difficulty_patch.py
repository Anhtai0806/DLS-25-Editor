import hashlib
import unittest
from pathlib import Path
from unittest.mock import patch

import career_difficulty_patch as difficulty


class CareerDifficultyPatchTest(unittest.TestCase):
    def test_checked_idempotent_patch(self):
        data = bytearray(difficulty.CAVE + len(difficulty.CODE))
        data[difficulty.HOOK:difficulty.HOOK + 4] = difficulty.ORIGINAL
        with patch.object(difficulty, 'EXPECTED_SHA256', hashlib.sha256(data).hexdigest()):
            result = difficulty.patch_library(bytes(data))
            self.assertEqual(difficulty.patch_library(result), result)
            self.assertEqual(result[difficulty.HOOK:difficulty.HOOK + 4], difficulty.BRANCH)
            self.assertEqual(result[difficulty.CAVE:difficulty.CAVE + len(difficulty.CODE)], difficulty.CODE)
            data[100] ^= 1
            with self.assertRaises(ValueError):
                difficulty.patch_library(bytes(data))


if __name__ == '__main__':
    unittest.main()
