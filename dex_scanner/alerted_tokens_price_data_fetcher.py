import os
import time
from datetime import datetime
from requests.exceptions import HTTPError
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

import utils
from dex_scanner import abis
from dex_scanner.data_types import SwapLog
from dex_scanner.external_clients import DefiLlama, MoralisSolana
from dex_scanner.logger import Logger
from dex_scanner.sc_events import Swap

from config import (
    Config,
    BaseConfig,
    BscConfig,
    EthereumConfig,
    PolygonConfig,
    SolanaConfig,
)


class AlertedTokensPriceDataFetcher:
    SECONDS_TO_SLEEP_ON_ERROR = 30 * 60

    def __init__(
        self,
        global_config: Config,
        chains_config: dict[
            str,
            BaseConfig | BscConfig | EthereumConfig | PolygonConfig | SolanaConfig,
        ],
    ) -> None:
        self.global_config = global_config
        self.chains_config = chains_config
        self.defillama = DefiLlama(
            EthereumConfig.CHAIN_ID_BY_NAME,
            EthereumConfig.WETH_ADDRESS,
        )

        self.logger = Logger(
            "alerted_tokens_price_data_fetcher",
            self.global_config.LOGS_DIR,
        )

    def _get_and_store_price_data_for_alerted_tokens(self, chain_ref_name: str) -> None:
        # Create a Web3 instance for the chain
        chain_config = self.chains_config[chain_ref_name]
        w3 = Web3(Web3.HTTPProvider(chain_config.WEB3_HTTP_PROVIDER))
        if chain_config.POA_CHAIN:
            w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)

        # Get the tokens alerted files
        tokens_alerted_files = os.listdir(
            self.chains_config[chain_ref_name].TOKENS_ALERTED_DIR
        )
        self.logger.info(
            f"Found {len(tokens_alerted_files)} alerted tokens files for {chain_ref_name}"
        )

        current_block = w3.eth.block_number
        blocks_to_get_price_data_for = (
            self.global_config.ALERTS_CHARTS_TIME_WINDOW_IN_SECS
            // chain_config.BLOCK_SECONDS
        )

        for file in tokens_alerted_files:
            self.logger.info(f"Processing file: {file}")
            try:
                # Check if we already have price data for this token
                token_price_data_file = os.path.join(
                    self.chains_config[chain_ref_name].TOKENS_ALERTED_PRICE_DATA_DIR,
                    file,
                )
                if os.path.exists(token_price_data_file):
                    existing_price_data = utils.load_json(token_price_data_file)

                    # Read the alerted token file
                    alerted_token_file = os.path.join(
                        self.chains_config[chain_ref_name].TOKENS_ALERTED_DIR,
                        file,
                    )
                    alerted_token_data = utils.load_json(alerted_token_file)
                    if (
                        alerted_token_data["block_alerted"]
                        < existing_price_data[-1]["block"]
                    ):
                        self.logger.info(
                            f"Price data file already exists for {file}, skipping."
                        )
                        continue
                else:
                    # Read the alerted token file
                    alerted_token_file = os.path.join(
                        self.chains_config[chain_ref_name].TOKENS_ALERTED_DIR,
                        file,
                    )
                    alerted_token_data = utils.load_json(alerted_token_file)

                # Check if the alert is old enough to fetch price data for
                to_block = (
                    alerted_token_data["block_alerted"] + blocks_to_get_price_data_for
                )
                if to_block > current_block:
                    self.logger.info(
                        f"Alerted token {file} is too recent, skipping price data fetch."
                    )
                    continue

                # Get pool tokens data
                pool_contract = w3.eth.contract(
                    address=alerted_token_data["pool_address"],
                    abi=abis.UNIV2_PAIR_ABI,
                )
                token_0 = pool_contract.functions.token0().call()
                token_1 = pool_contract.functions.token1().call()
                if token_0 in chain_config.BASE_TOKENS:
                    token = token_1
                    base_token = token_0
                else:
                    token = token_0
                    base_token = token_1

                # Get token decimals
                token_contract = w3.eth.contract(
                    address=token,
                    abi=abis.ERC20_ABI,
                )
                decimals = token_contract.functions.decimals().call()

                # Get the token price change data
                swaps = self._get_swaps_for_pool_decoded(
                    w3,
                    chain_config.REFERENCE_NAME,
                    alerted_token_data["pool_address"],
                    alerted_token_data["block_alerted"],
                    to_block,
                )
                token_usd_prices = self._get_token_usd_prices_per_block(
                    w3,
                    chain_config,
                    alerted_token_data["block_alerted"],
                    to_block,
                    token == token_0,
                    base_token == chain_config.WETH_ADDRESS,
                    decimals,
                    swaps,
                )
                from_block_timestamp = w3.eth.get_block(
                    alerted_token_data["block_alerted"]
                )["timestamp"]
                blocks_to_timestamps = self._get_timestamps_per_block(
                    from_block_timestamp,
                    chain_config.BLOCK_SECONDS,
                    alerted_token_data["block_alerted"],
                    to_block,
                )
                token_price_change_data = self._get_token_price_change_data(
                    chain_config.BLOCK_SECONDS,
                    alerted_token_data["block_alerted"],
                    to_block,
                    blocks_to_timestamps,
                    token_usd_prices,
                )
                utils.save_json(
                    token_price_change_data,
                    os.path.join(chain_config.TOKENS_ALERTED_PRICE_DATA_DIR, file),
                )
                self.logger.info(f"Saved price data for {file}")

            except Exception as e:
                self.logger.error(
                    f"Error processing file {file} for {chain_ref_name}: {e}"
                )
                self.logger.log_exception_stack_trace(e)
                continue

    def _get_and_store_price_data_for_solana_alerted_tokens(
        self,
        chain_ref_name: str,
    ) -> None:
        # Create a MoralisSolana instance for the chain
        chain_config = self.chains_config[chain_ref_name]
        moralis = MoralisSolana(chain_config.MORALIS_API_KEY)

        # Get the tokens alerted files
        tokens_alerted_files = os.listdir(chain_config.TOKENS_ALERTED_DIR)
        self.logger.info(
            f"Found {len(tokens_alerted_files)} alerted tokens files for {chain_ref_name}"
        )

        # Get and store price data for each alerted token
        for file in tokens_alerted_files:
            self.logger.info(f"Processing file: {file}")
            try:
                # Check if we already have price data for this token
                token_price_data_file = os.path.join(
                    chain_config.TOKENS_ALERTED_PRICE_DATA_DIR,
                    file,
                )
                if os.path.exists(token_price_data_file):
                    existing_price_data = utils.load_json(token_price_data_file)

                    # Read the alerted token file
                    alerted_token_file = os.path.join(
                        chain_config.TOKENS_ALERTED_DIR, file
                    )
                    alerted_token_data = utils.load_json(alerted_token_file)

                    if (
                        alerted_token_data["timestamp_alerted"]
                        < existing_price_data[-1]["timestamp"]
                    ):
                        self.logger.info(
                            f"Price data file already exists for {file}, skipping."
                        )
                        continue
                else:
                    # Read the alerted token file
                    alerted_token_file = os.path.join(
                        chain_config.TOKENS_ALERTED_DIR,
                        file,
                    )
                    alerted_token_data = utils.load_json(alerted_token_file)

                # Get candlestick data for the alerted token
                candlesticks = moralis.get_48h_candlestick_data(
                    alerted_token_data["pool_address"],
                    datetime.fromtimestamp(alerted_token_data["timestamp_alerted"]),
                )

                from_timestamp = alerted_token_data["timestamp_alerted"]
                to_timestamp = (
                    from_timestamp
                    + self.global_config.ALERTS_CHARTS_TIME_WINDOW_IN_SECS
                )
                prev_price = 0
                token_price_change_data = []
                for candle in candlesticks:
                    if candle["timestamp"] < from_timestamp:
                        continue
                    if candle["timestamp"] > to_timestamp:
                        break

                    if prev_price == 0:
                        change = 0.0
                    else:
                        change = (candle["open"] / prev_price - 1) * 100
                    token_price_change_data.append(
                        {
                            "timestamp": int(candle["timestamp"]),
                            "price": candle["open"],
                            "change": change,
                        }
                    )
                    prev_price = candle["open"]

                # Save the token price change data
                utils.save_json(
                    token_price_change_data,
                    os.path.join(chain_config.TOKENS_ALERTED_PRICE_DATA_DIR, file),
                )
                self.logger.info(f"Saved price data for {file}")

            except Exception as e:
                self.logger.error(
                    f"Error processing file {file} for {chain_ref_name}: {e}"
                )
                self.logger.log_exception_stack_trace(e)
                continue

    def _get_and_store_price_data_for_wbtc_and_weth(self) -> None:
        chain_config = self.chains_config[EthereumConfig.REFERENCE_NAME]
        w3 = Web3(Web3.HTTPProvider(chain_config.WEB3_HTTP_PROVIDER))

        # Determine from_block
        wbtc_usd_price_data_file = os.path.join(
            chain_config.CHAIN_DIR, "wbtc_usd_price_data.json"
        )
        weth_price_change_data_file = os.path.join(
            chain_config.CHAIN_DIR, "weth_usd_price_data.json"
        )
        if os.path.exists(wbtc_usd_price_data_file):
            self.logger.info("Determining from_block using latest WBTC price data")
            wbtc_usd_price_data = utils.load_json(wbtc_usd_price_data_file)
            from_block = self.defillama.get_block_at_timestamp(
                wbtc_usd_price_data[-1]["timestamp"] + 1
            )
        elif os.path.exists(weth_price_change_data_file):
            self.logger.info("Determining from_block using latest WETH price data")
            weth_usd_price_data = utils.load_json(weth_price_change_data_file)
            from_block = self.defillama.get_block_at_timestamp(
                weth_usd_price_data[-1]["timestamp"] + 1
            )
        else:
            # If not previous data exists, load from the oldest available block in the alerted tokens
            self.logger.info("Determining from_block using alerted tokens data")
            alerted_token_files = os.listdir(chain_config.TOKENS_ALERTED_PRICE_DATA_DIR)
            from_block = None
            for alerted_token_file in alerted_token_files:
                alerted_token_data = utils.load_json(
                    os.path.join(
                        chain_config.TOKENS_ALERTED_PRICE_DATA_DIR,
                        alerted_token_file,
                    )
                )
                if from_block is None or alerted_token_data[0]["block"] < from_block:
                    from_block = alerted_token_data[0]["block"]

        # Start fetching data
        to_block = w3.eth.block_number
        self.logger.info(
            f"Fetching WBTC and WETH prices from block {from_block} to {to_block}"
        )

        # Get WETH usd prices
        weth_swap_logs = self._get_swaps_for_pool_decoded(
            w3,
            chain_config.REFERENCE_NAME,
            chain_config.USD_WETH_UNIV2_POOL_ADDRESS,
            from_block,
            to_block,
        )
        weth_usd_prices = self._get_prices_per_block_from_swaps(
            from_block,
            to_block,
            chain_config.WETH_IS_TOKEN_0_IN_UNIV2_POOL,
            False,
            18,
            chain_config.USD_TOKEN_DECIMALS,
            weth_swap_logs,
            min_swap_amount_token=10**15,  # NOTE: This is to avoid MEV syncs
        )

        # Get WBTC usd prices
        wbtc_swap_logs = self._get_swaps_for_pool_decoded(
            w3,
            chain_config.REFERENCE_NAME,
            chain_config.WBTC_WETH_UNIV2_POOL_ADDRESS,
            from_block,
            to_block,
        )
        wbtc_weth_prices = self._get_prices_per_block_from_swaps(
            from_block,
            to_block,
            chain_config.WBTC_IS_TOKEN_0_IN_UNIV2_POOL,
            True,
            8,
            chain_config.USD_TOKEN_DECIMALS,  # Not used, but just passing it for consistency
            wbtc_swap_logs,
            min_swap_amount_token=10**3,  # NOTE: This is to avoid MEV syncs
        )
        wbtc_usd_prices = {}
        for block in range(from_block, to_block + 1):
            wbtc_usd_prices[block] = weth_usd_prices[block] * wbtc_weth_prices[block]

        # Get timestamps per block
        from_block_timestamp = w3.eth.get_block(from_block)["timestamp"]
        blocks_to_timestamps = self._get_timestamps_per_block(
            from_block_timestamp,
            chain_config.BLOCK_SECONDS,
            from_block,
            to_block,
        )

        # Get and store WETH price change data
        weth_price_change_data = self._get_token_price_change_data(
            chain_config.BLOCK_SECONDS,
            from_block,
            to_block,
            blocks_to_timestamps,
            weth_usd_prices,
        )
        if os.path.exists(weth_price_change_data_file):
            weth_existing_price_change_data = utils.load_json(
                weth_price_change_data_file
            )
        else:
            weth_existing_price_change_data = []
        weth_price_change_data = (
            weth_existing_price_change_data + weth_price_change_data
        )
        utils.save_json(
            weth_price_change_data,
            weth_price_change_data_file,
        )

        # Get and store WBTC price change data
        wbtc_price_change_data = self._get_token_price_change_data(
            chain_config.BLOCK_SECONDS,
            from_block,
            to_block,
            blocks_to_timestamps,
            wbtc_usd_prices,
        )
        if os.path.exists(wbtc_usd_price_data_file):
            wbtc_existing_price_change_data = utils.load_json(wbtc_usd_price_data_file)
        else:
            wbtc_existing_price_change_data = []
        wbtc_price_change_data = (
            wbtc_existing_price_change_data + wbtc_price_change_data
        )
        utils.save_json(
            wbtc_price_change_data,
            wbtc_usd_price_data_file,
        )

    def _get_swaps_for_pool_decoded(
        self,
        w3: Web3,
        chain_ref_name: str,
        pool_address: str,
        start_block: int,
        end_block: int,
    ) -> list[SwapLog]:
        retry_block_ranges = []

        def _process_batch(from_block: int, to_block: int) -> list[SwapLog]:
            try:
                logs = w3.eth.get_logs(
                    {
                        "address": pool_address,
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
                    spacing = 1_000 if chain_ref_name == "BSC" else 10_000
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
                        f"Error fetching logs for {chain_ref_name} from {from_block} to {to_block}: {exception_str}"
                    )
                    raise e
                return []

        swap_events = _process_batch(start_block, end_block)

        for _from_block, _to_block in retry_block_ranges:
            self.logger.info(f"Retrying block range {_from_block} - {_to_block}")
            retry_swap_events = self._get_swaps_for_pool_decoded(
                w3,
                chain_ref_name,
                pool_address,
                _from_block,
                _to_block,
            )
            swap_events.extend(retry_swap_events)

        return sorted(swap_events, key=lambda event: event.block)

    def _get_token_usd_prices_per_block(
        self,
        w3: Web3,
        chain_config: BaseConfig | BscConfig | EthereumConfig | PolygonConfig,
        from_block: int,
        to_block: int,
        token_is_token_0: bool,
        base_token_is_weth: bool,
        decimals: int,
        swaps: list[SwapLog],
    ) -> dict[int, float]:
        if base_token_is_weth:
            self.logger.info(
                "Fetching USDC/WETH prices to calculate prices per block ..."
            )
            weth_usd_swap_logs = self._get_swaps_for_pool_decoded(
                w3,
                chain_config.REFERENCE_NAME,
                chain_config.USD_WETH_UNIV2_POOL_ADDRESS,
                from_block,
                to_block,
            )
            weth_usd_prices = self._get_prices_per_block_from_swaps(
                from_block,
                to_block,
                chain_config.WETH_IS_TOKEN_0_IN_UNIV2_POOL,
                False,
                18,
                chain_config.USD_TOKEN_DECIMALS,
                weth_usd_swap_logs,
            )
            token_weth_prices = self._get_prices_per_block_from_swaps(
                from_block,
                to_block,
                token_is_token_0,
                base_token_is_weth,
                decimals,
                chain_config.USD_TOKEN_DECIMALS,
                swaps,
            )
            token_usd_prices = {}
            for block in range(from_block, to_block + 1):
                token_usd_prices[block] = (
                    weth_usd_prices[block] * token_weth_prices[block]
                )

        else:
            token_usd_prices = self._get_prices_per_block_from_swaps(
                from_block,
                to_block,
                token_is_token_0,
                base_token_is_weth,
                decimals,
                chain_config.USD_TOKEN_DECIMALS,
                swaps,
            )

        return token_usd_prices

    def _get_prices_per_block_from_swaps(
        self,
        from_block: int,
        to_block: int,
        token_is_token_0: bool,
        base_token_is_weth: bool,
        decimals: int,
        chain_usd_token_decimals: int,
        swaps: list[SwapLog],
        min_swap_amount_token: int = 0,
    ) -> dict[int, float]:
        price_at_block = {}
        first_block_in_swaps = None
        for swap in swaps:
            amount_0 = max(swap.amount_0_in, swap.amount_0_out)
            amount_1 = max(swap.amount_1_in, swap.amount_1_out)
            # Skip skims and syncs
            if amount_0 == 0 or amount_1 == 0:
                continue

            # Skip swaps that are small (syncs)
            if token_is_token_0:
                if amount_0 < min_swap_amount_token:
                    continue
            else:
                if amount_1 < min_swap_amount_token:
                    continue

            price = amount_1 / amount_0 if token_is_token_0 else amount_0 / amount_1
            if base_token_is_weth:
                price /= 10 ** (18 - decimals)
            else:
                price /= 10 ** (chain_usd_token_decimals - decimals)

            price_at_block[swap.block] = price
            if first_block_in_swaps is None:
                first_block_in_swaps = swap.block

        # BFill (If necessary)
        if first_block_in_swaps != from_block:
            for bfill_block in range(from_block, first_block_in_swaps):
                price_at_block[bfill_block] = price_at_block[first_block_in_swaps]

        # FFill
        last_available_block = first_block_in_swaps
        for block in range(first_block_in_swaps + 1, to_block + 1):
            if block not in price_at_block:
                price_at_block[block] = price_at_block[last_available_block]
            else:
                last_available_block = block

        return price_at_block

    def _get_timestamps_per_block(
        self,
        from_block_timestamp: int,
        chain_block_seconds: int,
        from_block: int,
        to_block: int,
    ) -> dict[int, int]:
        # NOTE: This is a small hack to make sure the timestamps align with rounded 5 minute intervals
        from_block_timestamp = (
            from_block_timestamp // chain_block_seconds
        ) * chain_block_seconds
        block_to_timestamp = {}
        for block in range(from_block, to_block + 1):
            block_to_timestamp[block] = from_block_timestamp
            from_block_timestamp += chain_block_seconds
        return block_to_timestamp

    def _get_token_price_change_data(
        self,
        chain_block_seconds: int,
        from_block: int,
        to_block: int,
        blocks_to_timestamps: dict[int, int],
        token_usd_prices: dict[int, float],
    ) -> list[dict]:
        # Determine price data start block
        from_block_timestamp = blocks_to_timestamps[from_block]
        price_data_start_timestamp = from_block_timestamp + (
            300 - (from_block_timestamp % 300)
        )
        price_data_start_block = from_block + (
            (price_data_start_timestamp - from_block_timestamp) // chain_block_seconds
        )

        raw_price_data = []
        blocks_in_a_period = 300 // chain_block_seconds
        for block in range(price_data_start_block, to_block, blocks_in_a_period):
            raw_price_data.append(
                {
                    "block": block,
                    "timestamp": blocks_to_timestamps[block],
                    "price": token_usd_prices[block],
                }
            )

        # Convert raw price data into percent change
        token_price_data = [
            {
                "block": raw_price_data[0]["block"],
                "timestamp": raw_price_data[0]["timestamp"],
                "price": raw_price_data[0]["price"],
                "change": 0.0,
            }
        ]
        for i in range(1, len(raw_price_data)):
            prev_price = raw_price_data[i - 1]["price"]
            current_price = raw_price_data[i]["price"]
            if prev_price == 0:
                change = 0.0
            else:
                change = (current_price / prev_price - 1) * 100
            token_price_data.append(
                {
                    "block": raw_price_data[i]["block"],
                    "timestamp": raw_price_data[i]["timestamp"],
                    "price": current_price,
                    "change": change,
                }
            )

        return token_price_data

    def run(self) -> None:
        self.logger.info("Started")

        while True:
            start_time = time.time()

            # Fetch alerted tokens price data for each chain
            try:
                for chain_ref_name in self.chains_config:
                    self.logger.info(
                        f"Fetching alerted tokens price data for {chain_ref_name}"
                    )
                    if chain_ref_name == SolanaConfig.REFERENCE_NAME:
                        self._get_and_store_price_data_for_solana_alerted_tokens(
                            chain_ref_name
                        )
                    else:
                        self._get_and_store_price_data_for_alerted_tokens(
                            chain_ref_name
                        )
                    self.logger.info(
                        f"Finished fetching alerted tokens price data for {chain_ref_name}"
                    )

            except Exception as e:
                self.logger.error(f"Ran into the following error: {e}")
                self.logger.log_exception_stack_trace(e)
                time.sleep(self.SECONDS_TO_SLEEP_ON_ERROR)
                continue

            # Fetch BTC (WBTC) and ETH (WETH) prices from Ethereum
            try:
                self.logger.info("Fetching BTC and ETH prices from Ethereum")
                self._get_and_store_price_data_for_wbtc_and_weth()
                self.logger.info("Finished fetching BTC and ETH prices from Ethereum")

            except Exception as e:
                self.logger.error(f"Ran into the following error: {e}")
                self.logger.log_exception_stack_trace(e)
                time.sleep(self.SECONDS_TO_SLEEP_ON_ERROR)
                continue

            # Sleep till next execution time
            exec_secs = time.time() - start_time
            secs_to_sleep = (
                self.global_config.ALERTS_CHARTS_TIME_WINDOW_IN_SECS - exec_secs
            )
            self.logger.info(
                f"Finished execution, sleeping for: {secs_to_sleep:.2f} secs"
            )
            if secs_to_sleep > 0:
                time.sleep(secs_to_sleep)
