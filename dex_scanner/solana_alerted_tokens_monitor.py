import os
import time
from telebot import TeleBot

import utils
from dex_scanner import tg_msg_templates
from dex_scanner.data_types import SolanaChainParameterConfig
from dex_scanner.external_clients import MoralisSolana
from dex_scanner.logger import Logger

from config import SolanaConfig


class SolanaAlertedTokensMonitor:
    SECONDS_TO_SLEEP_ON_ERROR = 5 * 60

    def __init__(self, chain_config: SolanaConfig) -> None:
        self.chain_config = chain_config

        self.tg_bot = TeleBot(
            token=self.chain_config.TG_BOT_TOKEN,
            parse_mode="HTML",
            disable_web_page_preview=True,
        )
        self.moralis = MoralisSolana(self.chain_config.MORALIS_API_KEY)

        _chain_parameter_config = utils.load_chain_parameter_config(
            self.chain_config.REFERENCE_NAME
        )
        self.chain_parameter_config = SolanaChainParameterConfig(
            **_chain_parameter_config
        )

        self.logger = Logger(
            f"monitor_{self.chain_config.REFERENCE_NAME}",
            self.chain_config.LOGS_DIR,
        )

    def _monitor_volume_spike(self, token_data: dict) -> None:
        analytics = self.moralis.get_token_analytics(token_data["address"])
        h1_volume = (
            analytics["totalBuyVolume"]["1h"] + analytics["totalSellVolume"]["1h"]
        )
        tw_to_hours = {"6h": 6}
        for tw in ["6h"]:
            avg_1h_vol = (
                analytics["totalBuyVolume"][tw] + analytics["totalSellVolume"][tw]
            ) / tw_to_hours[tw]

            if (
                h1_volume
                > avg_1h_vol * self.chain_parameter_config.volume_spike_multiplier
                and analytics["pricePercentChange"][tw]
                >= self.chain_parameter_config.volume_spike_min_price_change_percentage
            ):
                # Send alert
                self.logger.info(
                    f"Sending Volume Spike Alert for token {token_data['address']} on tw: {tw}, "
                    f"Volume Spike Multiplier: {self.chain_parameter_config.volume_spike_multiplier}, "
                    f"Min Price Change: {self.chain_parameter_config.volume_spike_min_price_change_percentage}%, "
                    f"1H token volume: {h1_volume}, "
                    f"TW 1H avg volume: {avg_1h_vol}, "
                    f"TW price change: {analytics['pricePercentChange'][tw]}%"
                )

                self.tg_bot.send_message(
                    self.chain_config.TG_SIGNALS_CHANNEL_ID,
                    tg_msg_templates.volume_spike_alert(
                        self.chain_config.REFERENCE_NAME,
                        token_data["name"],
                        token_data["symbol"],
                        token_data["address"],
                        token_data["pool_address"],
                        analytics["pricePercentChange"][tw] > 0,
                    ),
                )
                return

    def _get_wallet_token_balance(
        self,
        wallet_address: str,
        token_address: str,
    ) -> float:
        all_token_balances = self.moralis.get_address_token_balances(wallet_address)
        for token in all_token_balances:
            if token["mint"] == token_address:
                return float(token["amount"])
        return 0.0

    def _monitor_top_holder_balance_change(self, token_data: dict) -> dict:
        holders_that_sold = []
        token_data["top_holders"] = sorted(
            token_data["top_holders"], key=lambda x: x["balance"], reverse=True
        )
        for holder_number, holder in enumerate(token_data["top_holders"], 1):
            # Skip holders with little to no balance
            if holder["balance"] < 1.0:
                continue
            current_balance = self._get_wallet_token_balance(
                holder["address"],
                token_data["address"],
            )
            if current_balance <= (
                holder["balance"]
                * (
                    (
                        100
                        - self.chain_parameter_config.top_holder_min_sell_percentage_of_balance
                    )
                    / 100
                )
            ):
                holders_that_sold.append(
                    {
                        "holder_number": holder_number,
                        "prev_balance": holder["balance"],
                        "new_balance": current_balance,
                    }
                )
                holder["balance"] = current_balance

        # Send Alert if necessary
        if holders_that_sold:
            # Send alert
            self.logger.info(
                f"Sending Top holder balance change alert for token {token_data['address']}. "
                f"Holders that sold: {holders_that_sold}"
            )
            self.tg_bot.send_message(
                self.chain_config.TG_SIGNALS_CHANNEL_ID,
                tg_msg_templates.top_holder_balance_change_alert(
                    self.chain_config.REFERENCE_NAME,
                    token_data["name"],
                    token_data["symbol"],
                    token_data["address"],
                    token_data["pool_address"],
                    holders_that_sold,
                ),
            )

        return token_data

    def run(self) -> None:
        self.logger.info("Started")

        while True:
            start_time = time.time()

            _chain_parameter_config = utils.load_chain_parameter_config(
                self.chain_config.REFERENCE_NAME
            )
            self.chain_parameter_config = SolanaChainParameterConfig(
                **_chain_parameter_config
            )

            try:
                timestamp = int(time.time())
                tokens_alerted_files = os.listdir(self.chain_config.TOKENS_ALERTED_DIR)
                for file in tokens_alerted_files:
                    filepath = os.path.join(self.chain_config.TOKENS_ALERTED_DIR, file)
                    token_data = utils.load_json(filepath)

                    # Skip tokens that were alerted too long ago
                    if (
                        token_data["timestamp_alerted"]
                        + self.chain_config.SECONDS_TO_KEEP_MONITORING_TOKENS_AFTER_ALERT
                        < timestamp
                    ):
                        continue

                    self.logger.info(f"Scanning token: {token_data['address']}")

                    # # Scan Volume Spike
                    # try:
                    #     self._monitor_volume_spike(token_data)
                    # except Exception as e:
                    #     self.logger.error(
                    #         f"Could not monitor volume spike for token due to: {e}"
                    #     )
                    #     continue

                    # Scan top holders
                    try:
                        token_data = self._monitor_top_holder_balance_change(token_data)
                        utils.save_json(token_data, filepath)
                    except Exception as e:
                        self.logger.error(
                            f"Could not monitor top holder balance change for token due to: {e}"
                        )
                        continue

            except Exception as e:
                self.logger.error(
                    f"Ran into the following error while executing scan: {e}"
                )
                self.logger.log_exception_stack_trace(e)
                time.sleep(self.SECONDS_TO_SLEEP_ON_ERROR)
                continue

                # Sleep till next execution time
            exec_secs = time.time() - start_time
            secs_to_sleep = self.chain_config.MAX_SECONDS_BETWEEN_SCANS - exec_secs
            self.logger.info(f"Finished cycle scan, sleeping for: {secs_to_sleep:.2f}")
            if secs_to_sleep > 0:
                time.sleep(secs_to_sleep)
