import os
import re
import json
from datetime import datetime

from config import SUPPORTED_CHAINS_TO_CONFIG


def _get_chain_parameter_config_defaults(chain: str) -> dict:
    if chain == "SOL":
        return {
            "min_liquidity_in_usd": 20_000,
            "min_mcap_in_usd": 100_000,
            "max_mcap_in_usd": 10_000_000,
            "max_holding_percentage_top_5_holders": 25,
            "min_holder_count": 50,
            "min_24h_usd_volume_as_percentage_of_mcap": 25,
            "std_multiple_for_outlier": 2,
            "top_holder_min_sell_percentage_of_balance": 10,
            "volume_spike_multiplier": 2,
            "volume_spike_min_price_change_percentage": 50,
            "ignore_token_after_alert_seconds": convert_time_to_seconds(4, "hours"),
        }

    return {
        "min_swaps_for_pool_of_interest": 10,
        "min_liquidity_in_usd": 50_000,
        "min_mcap_in_usd": 1_000_000,
        "max_mcap_in_usd": 100_000_000,
        "max_tax": 10,
        "max_non_locked_liquidity_percentage": 10,
        "max_holding_percentage_top_5_holders": 25,
        "max_percentage_held_by_dev_wallet": 25,
        "min_holder_count": 50,
        "min_days_since_token_creation": 14,
        "min_days_since_trading_started": 7,
        "min_24h_usd_volume_as_percentage_of_mcap": 25,
        "active_addresses_hours": 24,
        "std_multiple_for_outlier": 2,
        "top_holder_min_sell_percentage_of_balance": 10,
        "volume_spike_multiplier": 2,
        "volume_spike_min_price_change_percentage": 50,
        "ignore_token_after_alert_seconds": convert_time_to_seconds(4, "hours"),
    }


def load_json(filepath: str) -> dict | list:
    infile = open(filepath, "r")
    object = json.load(infile)
    infile.close()
    return object


def save_json(object: dict | list, filepath: str) -> None:
    outfile = open(filepath, "w")
    json.dump(object, outfile, indent=4, default=str)
    outfile.close()


def strip_html_from_alert_text(alert_text: str) -> str:
    # Rm links section
    pattern = r"<u><b>Links</b></u>.*?(?:└|├) <a href=.*?TRADE NOW!</a>\n*"
    alert_text = re.sub(pattern, "", alert_text, flags=re.DOTALL)
    # Rm link tags
    alert_text = re.sub(r"<a href=[^>]*>([^<]*)</a>", r"\1", alert_text)
    # Rn common tags
    alert_text = alert_text.replace("<u>", "").replace("</u>", "")
    alert_text = alert_text.replace("<b>", "").replace("</b>", "")
    alert_text = alert_text.replace("<code>", "").replace("</code>", "")
    alert_text = alert_text.replace("<i>", "").replace("</i>", "")
    # Remove any remaining HTML tags
    alert_text = re.sub(r"<[^>]*>", "", alert_text)
    # Remove any double line breaks created by section removal
    alert_text = re.sub(r"\n\n+", "\n\n", alert_text)
    return alert_text


def save_txt(text: str, filepath: str) -> None:
    outfile = open(filepath, "w")
    outfile.write(text)
    outfile.close()


def convert_time_to_seconds(value: int, multiplier: str) -> int:
    if multiplier == "days":
        return value * 86400
    if multiplier == "hours":
        return value * 3600
    return value * 60


def convert_seconds_to_time(seconds: int) -> tuple[int, str]:
    if seconds % 86400 == 0:
        return seconds // 86400, "days"
    if seconds % 3600 == 0:
        return seconds // 3600, "hours"
    return seconds // 60, "minutes"


def get_week_of_month(dt: datetime) -> int:
    first_day = dt.replace(day=1)
    first_day_weekday = first_day.weekday()
    adjusted_day = dt.day + first_day_weekday
    week_of_month = (adjusted_day - 1) // 7 + 1
    return week_of_month


def load_chain_parameter_config(chain: str) -> dict:
    if chain not in SUPPORTED_CHAINS_TO_CONFIG:
        raise Exception(f"Chain {chain} not supported")
    filepath = os.path.join(SUPPORTED_CHAINS_TO_CONFIG[chain].CHAIN_DIR, "config.json")
    if not os.path.exists(filepath):
        return _get_chain_parameter_config_defaults(chain)
    return load_json(filepath)


def save_chain_parameter_config(chain: str, config: dict) -> None:
    if chain not in SUPPORTED_CHAINS_TO_CONFIG:
        raise Exception(f"Chain {chain} not supported")
    filepath = os.path.join(SUPPORTED_CHAINS_TO_CONFIG[chain].CHAIN_DIR, "config.json")
    save_json(config, filepath)


def load_chain_chart_config(chain: str) -> dict:
    """Load chart configuration for a specific chain."""
    if chain not in SUPPORTED_CHAINS_TO_CONFIG:
        raise Exception(f"Chain {chain} not supported")

    filepath = os.path.join(
        SUPPORTED_CHAINS_TO_CONFIG[chain].CHAIN_DIR, "chart_config.json"
    )
    if not os.path.exists(filepath):
        return {"time_window": "4H", "stop_loss": -50}
    return load_json(filepath)


def save_chain_chart_config(chain: str, config: dict) -> None:
    """Save chart configuration for a specific chain."""
    if chain not in SUPPORTED_CHAINS_TO_CONFIG:
        raise Exception(f"Chain {chain} not supported")

    filepath = os.path.join(
        SUPPORTED_CHAINS_TO_CONFIG[chain].CHAIN_DIR, "chart_config.json"
    )
    save_json(config, filepath)
