import time
import requests
from cachetools import cached, TTLCache


class GoPlus:
    BASE_URL = "https://api.gopluslabs.io/api/v1"

    def __init__(self, chain_id: int) -> None:
        self.session = requests.Session()
        self.chain_id = chain_id

    def _query(self, endpoint: str, params: dict) -> dict:
        url = self.BASE_URL + endpoint
        response = self.session.get(url, params=params)
        response.raise_for_status()
        return response.json()

    def _get_report(self, token: str) -> dict:
        report = self._query(
            f"/token_security/{self.chain_id}", {"contract_addresses": token}
        )["result"][token.lower()]
        # easy way to check if keys are in dict
        _ = report["is_open_source"] and report["token_symbol"]
        return report

    def _get_report_with_retries(self, token: str, retries: int) -> dict:
        report = {}
        retry_count = 0
        while True:
            try:
                report = self._get_report(token)
                break
            except Exception:
                retry_count += 1
                if retry_count > retries:
                    break
                time.sleep(retry_count)
        return report

    @cached(cache=TTLCache(maxsize=100, ttl=300))
    def get_report_data(self, token: str, retries: int = 5) -> dict | None:
        report = self._get_report_with_retries(token, retries)
        try:
            return {
                "name": report["token_name"],
                "symbol": report["token_symbol"],
                "is_honeypot": report["is_honeypot"] == "1",
                "holder_count": int(report["holder_count"]),
                "top_10_holders": report["holders"],
                "lp_holders": report["lp_holders"],
                "ownership_renounced": report["owner_address"]
                in ["", "0x0000000000000000000000000000000000000000"],
                "is_blacklisted": report.get("is_blacklisted") == "1",
                "is_mintable": report.get("is_mintable") == "1",
                "owner_change_balance": report.get("owner_change_balance") == "1",
                "is_antiwhale": report.get("is_anti_whale") == "1",
                "dexes": report["dex"],
                "creator_balance": float(report.get("creator_balance", 0)),
                "owner_balance": float(report.get("owner_balance", 0)),
            }
        except Exception:
            return None
