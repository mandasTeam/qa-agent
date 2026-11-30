import time
import unittest
import pytest
from datetime import datetime


class TestCupom(unittest.TestCase):
    def test_sem_assert(self):
        x = 1 + 1

    @unittest.skip("depois")
    def test_pulado(self):
        self.assertEqual(1, 1)

    def test_tautologia(self):
        self.assertTrue(True)

    def test_espera(self):
        time.sleep(0.5)
        self.assertIn("a", "abc")


def test_relogio():
    assert datetime.now().year > 2000


def test_raises():
    with pytest.raises(ValueError):
        int("x")


def test_assert_true():
    assert True
