import requests
from cachetools import cached, TTLCache


class DefiLlama:
    BASE_URL = "https://coins.llama.fi"

    def __init__(self, chain: str, weth_address: str) -> None:
        self.chain = chain
        self.weth_address = weth_address

    def get_coin_price_usd(self, coin_address: str) -> float:
        key = f"{self.chain}:{coin_address}"
        url = self.BASE_URL + "/prices/current/" + key
        response = requests.get(url)
        response.raise_for_status()
        return response.json()["coins"][key]["price"]

    @cached(cache=TTLCache(maxsize=1, ttl=120))
    def get_weth_usd_price(self) -> float:
        return self.get_coin_price_usd(self.weth_address)

    def get_block_at_timestamp(self, timestamp: int) -> int:
        url = f"https://coins.llama.fi/block/{self.chain}/{timestamp}"
        response = requests.get(url)
        response.raise_for_status()
        return response.json()["height"]
