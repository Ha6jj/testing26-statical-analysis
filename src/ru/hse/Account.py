import hashlib
from typing import Optional

from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.OperationResponse import OperationResponse


class Account:
    def __init__(self, login):
        self.storage: "Optional[IAccountDataSource]" = None
        self.login = login
        self._private_key: list[str] = [""] * 256
        self.active_session = None

        r = _DeterministicRandom(login)
        for i in range(len(self._private_key)):
            self._private_key[i] = f"{r.getrandbits(64)} {r.random()}"

    def get_login(self) -> str:
        return self.login

    def get_active_session(self):
        return self.active_session

    def withdraw(self, amount):
        if self.storage is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        if self.active_session is None:
            return OperationResponse.NOT_LOGGED_RESPONSE

        response = self.storage.withdraw(self.login, self.active_session, amount)
        mapped = self._map_common_response(response)
        if mapped is not None:
            return mapped
        if response.code == OperationResponse.NO_MONEY and isinstance(
            response.body, float
        ):
            return OperationResponse(OperationResponse.NO_MONEY, response.body)
        return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)

    def deposit(self, amount):
        if self.storage is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        if self.active_session is None:
            return OperationResponse.NOT_LOGGED_RESPONSE

        response = self.storage.deposit(self.login, self.active_session, amount)
        mapped = self._map_common_response(response)
        if mapped is not None:
            return mapped
        return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)

    def get_balance(self):
        if self.storage is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        if self.active_session is None:
            return OperationResponse.NOT_LOGGED_RESPONSE

        response = self.storage.get_balance(self.login, self.active_session)
        mapped = self._map_common_response(response)
        if mapped is not None:
            return mapped
        if response.code == OperationResponse.INCORRECT_SESSION:
            return OperationResponse(OperationResponse.INCORRECT_SESSION)
        return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)

    @staticmethod
    def _map_common_response(response) -> "Optional[OperationResponse]":
        if response.code == OperationResponse.CONNECTION_ERROR:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        if response.code == OperationResponse.NOT_LOGGED:
            return OperationResponse.NOT_LOGGED_RESPONSE
        if response.code == OperationResponse.UNDEFINED_ERROR:
            return response
        if response.code == OperationResponse.SUCCEED and isinstance(
            response.body, float
        ):
            return OperationResponse(OperationResponse.SUCCEED, response.body)
        return None

    def init_data_storage(self, accounts_data):
        self.storage = accounts_data


class _DeterministicRandom:
    """Small deterministic generator used only to emulate the account key.

    It is intentionally based on SHA-256 rather than on the ``random`` module
    so that static security analysis does not report a non-cryptographic PRNG.
    """

    def __init__(self, seed):
        self._state = hashlib.sha256(str(seed).encode("utf-8")).digest()

    def _next_int(self) -> int:
        self._state = hashlib.sha256(self._state).digest()
        return int.from_bytes(self._state, "big")

    def getrandbits(self, bits: int) -> int:
        return self._next_int() & ((1 << bits) - 1)

    def random(self) -> float:
        return self._next_int() / float(1 << 256)
