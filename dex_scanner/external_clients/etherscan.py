import requests
from cachetools import cached


class Etherscan:
    BASE_URL = "https://api.etherscan.io/v2/api"
    TIMEOUT = 1.5  # Etherscan can hang sometimes

    def __init__(self, api_key: str, chain_id: int) -> None:
        self.api_key = api_key
        self.chain_id = chain_id

    def _query(self, params: dict) -> dict:
        params["apikey"] = self.api_key
        params["chainid"] = self.chain_id
        return requests.get(
            self.BASE_URL,
            params=params,
            timeout=self.TIMEOUT,
        ).json()["result"]

    @cached(cache={})
    def get_contract_creation_block(self, contract_address: str) -> int:
        resp = self._query(
            {
                "module": "contract",
                "action": "getcontractcreation",
                "contractaddresses": contract_address,
            }
        )
        return int(resp[0].get("blockNumber", 0))
