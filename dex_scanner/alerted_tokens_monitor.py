import os
import time
from requests.exceptions import HTTPError
from telebot import TeleBot
from web3 import Web3
from web3.contract import Contract
from web3.middleware import ExtraDataToPOAMiddleware

import utils
from dex_scanner import abis, tg_msg_templates
from dex_scanner.data_types import ChainParameterConfig, SwapLog
from dex_scanner.external_clients import GoPlus
from dex_scanner.logger import Logger
from dex_scanner.sc_events import Swap

from config import BaseConfig, BscConfig, EthereumConfig, PolygonConfig


class AlertedTokensMonitor:
    SECONDS_TO_SLEEP_ON_ERROR = 5 * 60

    def __init__(
        self,
        chain_config: BaseConfig | BscConfig | EthereumConfig | PolygonConfig,
    ) -> None:
        self.chain_config = chain_config

        # Web3 & Telegram
        self.w3 = Web3(Web3.HTTPProvider(self.chain_config.WEB3_HTTP_PROVIDER))
        if self.chain_config.POA_CHAIN:
            self.w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
        self.tg_bot = TeleBot(
            token=self.chain_config.TG_BOT_TOKEN,
            parse_mode="HTML",
            disable_web_page_preview=True,
        )

        # Data APIs
        self.go_plus = GoPlus(self.chain_config.CHAIN_ID)

        # Configuration
        _chain_parameter_config = utils.load_chain_parameter_config(
            self.chain_config.REFERENCE_NAME
        )
        self.chain_parameter_config = ChainParameterConfig(**_chain_parameter_config)

        # Directories
        self.logger = Logger(
            f"monitor_{self.chain_config.REFERENCE_NAME}",
            self.chain_config.LOGS_DIR,
        )

    def _get_token_contract(self, token: str) -> Contract:
        return self.w3.eth.contract(
            address=token,
            abi=abis.ERC20_ABI,
        )

    def _get_pool_contract(self, pool: str) -> Contract:
        return self.w3.eth.contract(
            address=pool,
            abi=abis.UNIV2_PAIR_ABI,
        )

    def _get_all_swaps_for_pool_decoded(
        self,
        pool: str,
        start_block: int,
        end_block: int,
    ) -> list[SwapLog]:
        retry_block_ranges = []

        def _process_batch(from_block: int, to_block: int) -> list[SwapLog]:
            try:
                logs = self.w3.eth.get_logs(
                    {
                        "address": pool,
                        "topics": [Swap.get_topic_str()],
                        "fromBlock": from_block,
                        "toBlock": to_block,
                    }
                )
                return [Swap.decode_log(log) for log in logs]
            except Exception as e:
                exception_str = str(e)
                if isinstance(e, HTTPError):
                    exception_str += e.response.text
                # 10K block range response
                if "-32600" in exception_str:
                    spacing = (
                        1_000 if self.chain_config.REFERENCE_NAME == "BSC" else 10_000
                    )
                    for __from_block in range(from_block, to_block, spacing):
                        __to_block = min(__from_block + spacing - 1, to_block)
                        retry_block_ranges.append((__from_block, __to_block))
                # Reduce block range response
                elif "-32602" in exception_str:
                    midpoint = (from_block + to_block) // 2
                    retry_block_ranges.append((from_block, midpoint))
                    retry_block_ranges.append((midpoint + 1, to_block))
                else:
                    self.logger.error(
                        f"Error fetching logs from {from_block} to {to_block}: {e}"
                    )
                    self.logger.log_exception_stack_trace(e)
                return []

        swap_events = _process_batch(start_block, end_block)

        for _from_block, _to_block in retry_block_ranges:
            self.logger.info(f"Retrying block range {_from_block} - {_to_block}")
            retry_swap_events = self._get_all_swaps_for_pool_decoded(
                pool, _from_block, _to_block
            )
            swap_events.extend(retry_swap_events)

        return sorted(swap_events, key=lambda event: event.block)

    def _monitor_volume_spike(
        self,
        token_address: str,
        pool_address: str,
        current_block: int,
    ) -> None:
        # Get Pool Token Indexes
        token_address = Web3.to_checksum_address(token_address)
        pool_contract = self._get_pool_contract(pool_address)
        token_0 = pool_contract.functions.token0().call()

        # Make calculations
        blocks_per_hour = 3600 // self.chain_config.BLOCK_SECONDS
        from_block = current_block - 2 * blocks_per_hour
        swaps = self._get_all_swaps_for_pool_decoded(
            pool_address,
            from_block,
            current_block,
        )
        tracking = {
            "1H": {"mark_block": current_block - blocks_per_hour},
            "2H": {"mark_block": from_block},
        }
        for tw in tracking:
            tracking[tw]["base_token_volume"] = 0
            tracking[tw]["price"] = None

        for swap in swaps:
            # Skips skims and syncs
            amount_0 = max(swap.amount_0_in, swap.amount_0_out)
            amount_1 = max(swap.amount_1_in, swap.amount_1_out)
            if amount_0 == 0 or amount_1 == 0:
                continue

            # Add volume and calcualte price if necessary
            base_token_volume = amount_1 if token_address == token_0 else amount_0
            for tw in tracking:
                if swap.block >= tracking[tw]["mark_block"]:
                    tracking[tw]["base_token_volume"] += base_token_volume

                # Calculate price using the block data from
                # the first block inside the time window
                # NOTE: _get_all_swaps_for_pools_decoded returns in ascending block order
                if (
                    swap.block >= tracking[tw]["mark_block"]
                    and tracking[tw]["price"] is None
                ) or (swap == swaps[-1] and tw == "2H"):
                    if token_address == token_0:
                        tracking[tw]["price"] = amount_1 / amount_0
                    else:
                        tracking[tw]["price"] = amount_0 / amount_1

        # Look into Time Windoes
        tw_to_hours = {"2H": 2}
        for tw in ["2H"]:
            avg_1h_vol = tracking[tw]["base_token_volume"] / tw_to_hours[tw]

            # Calculate price change percentage
            price_change_percentage = (
                (tracking["1H"]["price"] / tracking[tw]["price"]) - 1
            ) * 100

            if (
                tracking["1H"]["base_token_volume"]
                > avg_1h_vol * self.chain_parameter_config.volume_spike_multiplier
                and price_change_percentage
                >= self.chain_parameter_config.volume_spike_min_price_change_percentage
            ):
                # Send Alert
                self.logger.info(
                    f"Sending Volume Spike Alert for token {token_address} on tw: {tw}, "
                    f"Volume Spike Multiplier: {self.chain_parameter_config.volume_spike_multiplier}, "
                    f"Min Price Change: {self.chain_parameter_config.volume_spike_min_price_change_percentage}%, "
                    f"1H base token volume: {tracking['1H']['base_token_volume']}, "
                    f"TW base token volume: {tracking[tw]['base_token_volume']}, "
                    f"TW 1H avg volume: {avg_1h_vol}, "
                    f"1h Price: {tracking['1H']['price']}, "
                    f"TW price: {tracking[tw]['price']}, "
                    f"Price change: {price_change_percentage:.2f}%"
                )
                gp_report = self.go_plus.get_report_data(token_address)
                if gp_report is None:
                    raise Exception("Could not obtain Go+ report")
                self.tg_bot.send_message(
                    self.chain_config.TG_SIGNALS_CHANNEL_ID,
                    tg_msg_templates.volume_spike_alert(
                        self.chain_config.REFERENCE_NAME,
                        gp_report["name"],
                        gp_report["symbol"],
                        token_address,
                        pool_address,
                        tracking["1H"]["price"] > tracking[tw]["price"],
                    ),
                )
                return

    def _monitor_top_holder_balance_change(self, token_data: dict) -> dict:
        # Get token decimals
        token_contract = self._get_token_contract(
            Web3.to_checksum_address(token_data["address"])
        )
        decimals = token_contract.functions.decimals().call()

        # Check if any holder sold
        holders_that_sold = []
        token_data["top_holders"] = sorted(
            token_data["top_holders"],
            key=lambda x: x["balance"],
            reverse=True,
        )
        for holder_number, holder in enumerate(token_data["top_holders"], 1):
            # Skip holders with little to no balance
            if holder["balance"] < 1.0:
                continue
            current_balance = token_contract.functions.balanceOf(
                Web3.to_checksum_address(holder["address"])
            ).call()
            current_balance /= 10**decimals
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

        # Send alert if necessary
        if holders_that_sold:
            # Send Alert
            self.logger.info(
                f"Sending Top holder balance change alert for token {token_data['address']}. "
                f"Holders that sold: {holders_that_sold}"
            )
            gp_report = self.go_plus.get_report_data(token_data["address"])
            if gp_report is None:
                raise Exception("Could not obtain Go+ report")
            # TODO: This
            self.tg_bot.send_message(
                self.chain_config.TG_SIGNALS_CHANNEL_ID,
                tg_msg_templates.top_holder_balance_change_alert(
                    self.chain_config.REFERENCE_NAME,
                    gp_report["name"],
                    gp_report["symbol"],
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
            self.chain_parameter_config = ChainParameterConfig(
                **_chain_parameter_config
            )

            try:
                current_block = self.w3.eth.block_number
                tokens_alerted_files = os.listdir(self.chain_config.TOKENS_ALERTED_DIR)
                for file in tokens_alerted_files:
                    filepath = os.path.join(self.chain_config.TOKENS_ALERTED_DIR, file)
                    token_data = utils.load_json(filepath)

                    # Skip tokens that were alerted too long ago
                    if (
                        token_data["block_alerted"]
                        + (
                            self.chain_config.SECONDS_TO_KEEP_MONITORING_TOKENS_AFTER_ALERT
                            // self.chain_config.BLOCK_SECONDS
                        )
                        < current_block
                    ):
                        continue

                    self.logger.info(f"Scanning token: {token_data['address']}")

                    # Scan Volume Spike
                    try:
                        self._monitor_volume_spike(
                            token_data["address"],
                            token_data["pool_address"],
                            current_block,
                        )
                    except Exception as e:
                        self.logger.error(
                            f"Could not monitor volume spike for token due to: {e}"
                        )
                        continue

                    # # Scan Top Holders
                    # try:
                    #     token_data = self._monitor_top_holder_balance_change(token_data)
                    #     utils.save_json(token_data, filepath)
                    # except Exception as e:
                    #     self.logger.error(
                    #         f"Could not monitor top holder balance change for token due to: {e}"
                    #     )
                    #     continue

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
