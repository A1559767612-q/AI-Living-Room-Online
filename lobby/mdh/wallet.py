"""Kimi Code · reviewed for server-side M$ reservations."""
from decimal import Decimal, InvalidOperation
from threading import RLock

__all__ = ["Wallet"]


class Wallet:
    def __init__(self, initial):
        initial = self._to_decimal(initial)
        if not initial.is_finite() or initial < 0:
            raise ValueError("initial balance must be finite and non-negative")

        self._balance = initial
        self._available = initial
        self._operations = {}
        self._lock = RLock()

    @staticmethod
    def _to_decimal(value):
        try:
            if type(value) not in (str,int,Decimal):
                raise ValueError("use decimal strings for money")
            n = Decimal(value)
            if not n.is_finite() or n.adjusted()>15 or n.as_tuple().exponent < -10:
                raise ValueError("unsupported money precision")
            return n
        except (InvalidOperation, TypeError, ValueError, OverflowError) as exc:
            raise ValueError("invalid decimal value") from exc

    @staticmethod
    def _validate_op_id(op_id):
        if not isinstance(op_id,str) or not 0<len(op_id)<=100:
            raise ValueError("invalid operation id")

    @property
    def balance(self):
        with self._lock:
            return self._balance

    @property
    def available(self):
        with self._lock:
            return self._available

    def credit(self, amount):
        amount = self._to_decimal(amount)
        with self._lock:
            self._balance += amount
            self._available += amount

    def hold(self, op_id, amount):
        self._validate_op_id(op_id)
        amount = self._to_decimal(amount)
        if not amount.is_finite() or amount <= 0:
            raise ValueError("hold amount must be finite and positive")

        with self._lock:
            operation = self._operations.get(op_id)
            if operation is not None:
                held_amount, _ = operation
                if held_amount != amount:
                    raise ValueError("op_id conflicts with a different amount")
                return

            if amount > self._available:
                raise ValueError("insufficient available balance")

            self._available -= amount
            self._operations[op_id] = (amount, "held")

    def release(self, op_id):
        self._validate_op_id(op_id)

        with self._lock:
            operation = self._operations.get(op_id)
            if operation is None:
                raise ValueError("unknown op_id")

            amount, state = operation
            if state == "released":
                return
            if state == "captured":
                raise ValueError("captured funds cannot be released")

            self._available += amount
            self._operations[op_id] = (amount, "released")

    def capture(self, op_id):
        self._validate_op_id(op_id)

        with self._lock:
            operation = self._operations.get(op_id)
            if operation is None:
                raise ValueError("unknown op_id")

            amount, state = operation
            if state == "captured":
                return
            if state == "released":
                raise ValueError("released funds cannot be captured")

            self._balance -= amount
            self._operations[op_id] = (amount, "captured")
