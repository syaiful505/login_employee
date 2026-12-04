# -*- coding: utf-8 -*-

"""Unit tests for the pure-Python password helpers.

These helpers have no Odoo dependency, so they can be tested with
``TransactionCase`` while keeping the cases small and fast.
"""

from odoo.tests import TransactionCase, tagged

from ..models.hr_employee import (
    _MIN_PASSWORD_ITERATIONS,
    _PASSWORD_ITERATIONS,
    _PASSWORD_SCHEME,
    _b64decode,
    _b64encode,
    _hash_employee_password,
    _is_employee_password_hash,
    _verify_employee_password,
)


@tagged('post_install', '-at_install')
class TestPasswordHelpers(TransactionCase):
    """Tests for password hashing and verification helpers."""

    def test_b64_roundtrip(self):
        """Base64url helpers must roundtrip arbitrary bytes."""
        for raw in (b'', b'a', b'abc', bytes(range(256)), 'unicode-café'.encode('utf-8')):
            self.assertEqual(_b64decode(_b64encode(raw)), raw)

    def test_hash_has_expected_shape(self):
        """A hash must be made of scheme, iterations, salt and digest."""
        hashed = _hash_employee_password('correct horse battery staple')
        scheme, iterations, salt, digest = hashed.split('$', 3)
        self.assertEqual(scheme, _PASSWORD_SCHEME)
        self.assertEqual(int(iterations), _PASSWORD_ITERATIONS)
        self.assertEqual(len(_b64decode(salt)), 16)
        self.assertEqual(len(_b64decode(digest)), 32)

    def test_hash_is_salted(self):
        """Two hashes of the same password must differ (random salt)."""
        first = _hash_employee_password('same-password')
        second = _hash_employee_password('same-password')
        self.assertNotEqual(first, second)

    def test_verify_accepts_correct_password(self):
        hashed = _hash_employee_password('Sup3r-Secr3t')
        self.assertTrue(_verify_employee_password(hashed, 'Sup3r-Secr3t'))

    def test_verify_rejects_wrong_password(self):
        hashed = _hash_employee_password('Sup3r-Secr3t')
        self.assertFalse(_verify_employee_password(hashed, 'sup3r-secr3t'))
        self.assertFalse(_verify_employee_password(hashed, ''))

    def test_verify_rejects_garbage_stored_value(self):
        for stored in (None, '', 'not-a-hash', 'a$b$c', 'x$1$2$3'):
            self.assertFalse(
                _verify_employee_password(stored, 'anything'),
                msg='Stored value %r must never validate' % stored,
            )

    def test_verify_rejects_unsafe_iteration_count(self):
        """Iteration counts outside the allowed window must be refused."""
        salt = _b64encode(b'0' * 16)
        digest = _b64encode(b'0' * 32)
        for iterations in (_MIN_PASSWORD_ITERATIONS - 1, 2_000_000):
            stored = '%s$%s$%s$%s' % (_PASSWORD_SCHEME, iterations, salt, digest)
            self.assertFalse(_verify_employee_password(stored, 'x'))

    def test_is_employee_password_hash(self):
        self.assertTrue(_is_employee_password_hash(_hash_employee_password('12345678')))
        self.assertFalse(_is_employee_password_hash('plain-text'))
        self.assertFalse(_is_employee_password_hash(None))
        self.assertFalse(_is_employee_password_hash(12345))

