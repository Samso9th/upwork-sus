import requests


class CoinMarketCap:
    BASE_URL = "https://pro-api.coinmarketcap.com/v1"

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def _query(self, endpoint: str, params: dict = None) -> dict:
        headers = {
            "Accepts": "application/json",
            "X-CMC_PRO_API_KEY": self.api_key,
        }
        url = self.BASE_URL + endpoint
        response = requests.get(url, headers=headers, params=params)
        response.raise_for_status()
        return response.json()

    def get_listings(self, min_mcap: int) -> list[dict]:
        """NOTE: Some mcaps below min_mcap may be returned due to wrapped versions of coins"""
        return self._query(
            "/cryptocurrency/listings/latest",
            params={"limit": 5_000, "market_cap_min": min_mcap},
        )["data"]
