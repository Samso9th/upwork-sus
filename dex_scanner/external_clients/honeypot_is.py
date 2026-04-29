import time
import requests


class HoneypotIs:
    BASE_URL = "https://api.honeypot.is/v2"

    def __init__(self, chain_id: int) -> None:
        self.session = requests.Session()
        self.chain_id = chain_id

    def _query(self, endpoint: str, params: dict) -> dict:
        url = self.BASE_URL + endpoint
        params["chainId"] = self.chain_id
        response = self.session.get(url, params=params)
        response.raise_for_status()
        return response.json()

    def _get_report(
        self,
        token_address: str,
        pair_address: str | None,
    ) -> dict:
        params = {"address": token_address}
        if pair_address is not None:
            params["pair"] = pair_address
        return self._query("/IsHoneypot", params)

    def _get_report_with_retries(
        self,
        token_address: str,
        pair_address: str | None,
        retries: int,
    ) -> dict:
        report = {}
        retry_count = 0
        while True:
            try:
                report = self._get_report(token_address, pair_address)
                break
            except Exception:
                retry_count += 1
                if retry_count > retries:
                    break
                time.sleep(0.5)
        return report

    def get_report_data(
        self,
        token_address: str,
        pair_address: str | None = None,
        retries: int = 5,
    ) -> dict | None:
        report = self._get_report_with_retries(token_address, pair_address, retries)
        try:
            return {
                "is_open_source": report["contractCode"]["openSource"],
                "is_honeypot": report["honeypotResult"]["isHoneypot"],
                "buy_tax": report["simulationResult"]["buyTax"],
                "sell_tax": report["simulationResult"]["sellTax"],
            }
        except Exception:
            return None
