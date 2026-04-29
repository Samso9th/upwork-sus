import os
import time
import eth_abi
import statistics
from cachetools import cached, TTLCache
from datetime import datetime, timezone
from requests.exceptions import HTTPError
from telebot import TeleBot
from web3 import Web3
from web3.contract import Contract
from web3.exceptions import ContractLogicError
from web3.middleware import ExtraDataToPOAMiddleware
from web3.types import LogReceipt

import utils
from dex_scanner import abis, chart, tg_msg_templates
from dex_scanner.data_types import ChainParameterConfig, SwapLog, TransferLog
from dex_scanner.external_clients import (
    DefiLlama,
    DexScreener,
    Etherscan,
    GoPlus,
    HoneypotIs,
)
from dex_scanner.logger import Logger
from dex_scanner.sc_events import Swap, Transfer
from dex_scanner.scan_responses import HandlePoolResponse

from config import BaseConfig, BscConfig, EthereumConfig, PolygonConfig


class Scanner:
    SECONDS_TO_SLEEP_ON_ERROR = 60

    NON_HOLDER_ADDRESSES = [
        # These are lowercase for proper comparison since values
        # compared against are not guaranteed to be checksummed
        "0x000000000000000000000000000000000000dead",
        "0x0000000000000000000000000000000000000000",
    ]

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
        self.defi_llama = DefiLlama(
            self.chain_config.CHAIN_ID_BY_NAME,
            self.chain_config.WETH_ADDRESS,
        )
        self.dex_screener = DexScreener(self.chain_config.CHAIN_ID_BY_NAME)
        self.etherscan = Etherscan(
            self.chain_config.ETHERSCAN_API_KEY,
            self.chain_config.CHAIN_ID,
        )
        self.go_plus = GoPlus(self.chain_config.CHAIN_ID)
        self.honeypot_is = HoneypotIs(self.chain_config.CHAIN_ID)

        # Filter configuration
        _chain_parameter_config = utils.load_chain_parameter_config(
            self.chain_config.REFERENCE_NAME
        )
        self.chain_parameter_config = ChainParameterConfig(**_chain_parameter_config)

        # Directories
        self.logger = Logger(
            f"scanner_{self.chain_config.REFERENCE_NAME}",
            self.chain_config.LOGS_DIR,
        )

        # State
        self._ignorable_pools = {}

    def _add_pool_to_ignore(self, pool: str, ignore_till_block: int) -> None:
        self._ignorable_pools[pool] = ignore_till_block

    def _pool_is_ignorable(self, pool: str, at_block: int) -> bool:
        if pool in self._ignorable_pools:
            return self._ignorable_pools[pool] >= at_block
        return False

    def _get_swap_logs(self, from_block: int, to_block: int) -> list[LogReceipt]:
        return self.w3.eth.get_logs(
            {
                "fromBlock": from_block,
                "toBlock": to_block,
                "topics": [Swap.get_topic_str()],
            }
        )

    @cached(cache=TTLCache(maxsize=50, ttl=600))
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

    def _filter_pools_of_interest_by_log_count(
        self,
        logs: list[LogReceipt],
    ) -> list[str]:
        # Aggregate logs by pool
        pool_to_log_count = {}
        for log in logs:
            if log.address not in pool_to_log_count:
                pool_to_log_count[log.address] = 0
            pool_to_log_count[log.address] += 1

        # Filter pools of interest by min swap count
        pools_of_interest = []
        for pool_addr in pool_to_log_count:
            if (
                pool_to_log_count[pool_addr]
                >= self.chain_parameter_config.min_swaps_for_pool_of_interest
            ):
                pools_of_interest.append(pool_addr)

        return pools_of_interest

    def _get_pool_contract(self, pool: str) -> Contract:
        return self.w3.eth.contract(
            address=pool,
            abi=abis.UNIV2_PAIR_ABI,
        )

    def _get_token_contract(self, token: str) -> Contract:
        return self.w3.eth.contract(
            address=token,
            abi=abis.ERC20_ABI,
        )

    def _pool_has_exactly_one_supported_base_token(
        self,
        token_0_address: str,
        token_1_address: str,
    ) -> bool:
        token_0_in_base_tokens = token_0_address in self.chain_config.BASE_TOKENS
        token_1_in_base_tokens = token_1_address in self.chain_config.BASE_TOKENS
        if not (token_0_in_base_tokens or token_1_in_base_tokens):
            return False

        if token_0_in_base_tokens and token_1_in_base_tokens:
            return False

        return True

    def _get_token_and_base_token(
        self,
        token_0_address: str,
        token_1_address: str,
    ) -> tuple[str, str]:
        if token_0_address in self.chain_config.BASE_TOKENS:
            return token_1_address, token_0_address
        return token_0_address, token_1_address

    def _calculate_liquidity_usd(
        self,
        base_token_is_token_0: bool,
        base_token_is_weth: bool,
        reserves: list[int],
    ) -> float:
        base_token_reserves = reserves[0] if base_token_is_token_0 else reserves[1]

        if base_token_is_weth:
            weth_usd_price = self.defi_llama.get_weth_usd_price()
            base_token_reserves_usd_value = (
                base_token_reserves / 10**18
            ) * weth_usd_price
        else:
            # USDC / USDT
            base_token_reserves_usd_value = base_token_reserves / 10**6

        return base_token_reserves_usd_value * 2

    def _calculate_mcap_usd(
        self,
        token_is_token_0: bool,
        base_token_is_weth: bool,
        reserves: list[int],
        decimals: int,
        total_supply: int,
    ) -> float:
        if token_is_token_0:
            price = reserves[1] / reserves[0] if reserves[0] != 0 else 0.0
        else:
            price = reserves[0] / reserves[1] if reserves[1] != 0 else 0.0

        if base_token_is_weth:
            weth_usd_price = self.defi_llama.get_weth_usd_price()
            price_in_weth = price / (10 ** (18 - decimals))
            usd_price = price_in_weth * weth_usd_price
        else:
            # USDC / USDT
            usd_price = price / (
                10 ** (self.chain_config.USD_TOKEN_DECIMALS - decimals)
            )

        return total_supply * usd_price

    def _passes_min_creation_blocks(
        self,
        pool_address: str,
        at_block: int,
        token_creation_block: int,
    ) -> bool:
        blocks_since_creation = at_block - token_creation_block

        min_blocks_since_token_creation = (
            self.chain_parameter_config.min_days_since_token_creation
            * (86_400 // self.chain_config.BLOCK_SECONDS)
        )
        if blocks_since_creation < min_blocks_since_token_creation:
            self.logger.info(
                f"Pool's {pool_address} token has not been live long enough. Days since creation: {blocks_since_creation / (86_400 // self.chain_config.BLOCK_SECONDS)}"
            )
            self._add_pool_to_ignore(
                pool_address,
                token_creation_block + min_blocks_since_token_creation,
            )
            return False

        min_blocks_since_trading_started = (
            self.chain_parameter_config.min_days_since_trading_started
            * (86_400 // self.chain_config.BLOCK_SECONDS)
        )
        if blocks_since_creation < min_blocks_since_trading_started:
            self.logger.info(
                f"Pool's {pool_address} token has not been trading long enough. Days since trading: {blocks_since_creation / (86_400 // self.chain_config.BLOCK_SECONDS)}"
            )
            self._add_pool_to_ignore(
                pool_address,
                token_creation_block + min_blocks_since_trading_started,
            )
            return False

        return True

    def _calculate_24h_usd_volume(
        self,
        at_block: int,
        base_token_is_token_0: bool,
        base_token_is_weth: bool,
        swaps: list[SwapLog],
    ) -> float:
        _24h_base_token_volume = 0
        block_24h_ago = at_block - (86_400 // self.chain_config.BLOCK_SECONDS)
        for swap in swaps:
            if swap.block < block_24h_ago:
                continue
            if base_token_is_token_0:
                _24h_base_token_volume += swap.amount_0_in + swap.amount_0_out
            else:
                _24h_base_token_volume += swap.amount_1_in + swap.amount_1_out

        if base_token_is_weth:
            weth_usd_price = self.defi_llama.get_weth_usd_price()
            return (_24h_base_token_volume / 10**18) * weth_usd_price

        # USDC / USDT
        return _24h_base_token_volume / 10**6

    def _handle_pool_of_interest(
        self,
        pool_address: str,
        at_block: int,
    ) -> HandlePoolResponse:
        # Check if ignorable pool
        if self._pool_is_ignorable(pool_address, at_block):
            self.logger.info(f"Pool {pool_address} is ignorable")
            return HandlePoolResponse.IGNORABLE

        # Check if uniswap pool
        pool_contract = self._get_pool_contract(pool_address)
        try:
            factory = pool_contract.functions.factory().call()
        except ContractLogicError:
            factory = ""
        if factory != self.chain_config.UNIV2_FACTORY_ADDRESS:
            self.logger.info(f"Pool {pool_address} is not a uniswap pool")
            self._add_pool_to_ignore(pool_address, at_block * 10**6)
            return HandlePoolResponse.NOT_UNIV2

        # Get Tokens
        token_0 = pool_contract.functions.token0().call()
        token_1 = pool_contract.functions.token1().call()

        # Make sure only one of the tokens of the supported base tokens
        if not self._pool_has_exactly_one_supported_base_token(token_0, token_1):
            self.logger.info(
                f"Pool {pool_address} doesn't have exactly one of the supported base tokens"
            )
            self._add_pool_to_ignore(pool_address, at_block * 10**6)
            return HandlePoolResponse.NOT_EXACTLY_ONE_SUPPORTED_BASE_TOKEN

        # Determine pool "token" and "base_token"
        token, base_token = self._get_token_and_base_token(token_0, token_1)

        # Check if in ignorable base token token
        if token in self.chain_config.IGNORABLE_BASE_TOKENS:
            self.logger.info(f"Pool's {pool_address} token in IGNORABLE_BASE_TOKENS")
            self._add_pool_to_ignore(pool_address, at_block * 10**6)
            return HandlePoolResponse.IGNORABLE

        # Get pool reserves
        reserves = pool_contract.functions.getReserves().call()

        # Calculate liquidity
        liquidity_usd = self._calculate_liquidity_usd(
            base_token == token_0,
            base_token == self.chain_config.WETH_ADDRESS,
            reserves,
        )

        # Check min liquidity requirement
        if liquidity_usd < self.chain_parameter_config.min_liquidity_in_usd:
            self.logger.info(
                f"Pool {pool_address} doesn't meet min liquidity: {liquidity_usd}"
            )
            return HandlePoolResponse.MIN_LIQUIDITY

        # Get Decimals and Total Supply
        token_contract = self._get_token_contract(token)
        try:
            decimals = token_contract.functions.decimals().call()
            total_supply = token_contract.functions.totalSupply().call()
            total_supply /= 10**decimals
        except Exception:
            self.logger.info(f"Token {token} not a valid ERC20")
            self._add_pool_to_ignore(pool_address, at_block * 10**6)
            return HandlePoolResponse.NOT_VALID_ERC20

        # Check Market Cap range requirement
        mcap_usd = self._calculate_mcap_usd(
            token == token_0,
            base_token == self.chain_config.WETH_ADDRESS,
            reserves,
            decimals,
            total_supply,
        )
        if (
            mcap_usd < self.chain_parameter_config.min_mcap_in_usd
            or mcap_usd > self.chain_parameter_config.max_mcap_in_usd
        ):
            self.logger.info(
                f"Token in pool {pool_address} doesn't meet mcap range: {mcap_usd}"
            )
            return HandlePoolResponse.MCAP_RANGE

        # Token creation block
        try:
            token_creation_block = self.etherscan.get_contract_creation_block(token)
        except Exception as e:
            self.logger.info(
                f"Could not get token creation block for {token}. Error: {e}"
            )
            return HandlePoolResponse.ERROR
        if not self._passes_min_creation_blocks(
            pool_address,
            at_block,
            token_creation_block,
        ):
            return HandlePoolResponse.MIN_CREATION_BLOCKS

        # Get honeypot report and filter by it
        if self.chain_config.REFERENCE_NAME != PolygonConfig.REFERENCE_NAME:
            hp_report = self.honeypot_is.get_report_data(token, pool_address)
            if hp_report is None:
                self.logger.info(
                    f"Could not get HP report for {pool_address}. Skipping"
                )
                return HandlePoolResponse.ERROR
            if not hp_report["is_open_source"]:
                self.logger.info(f"Pool {pool_address} token not verified")
                self._add_pool_to_ignore(pool_address, at_block * 10**6)
                return HandlePoolResponse.NOT_OPEN_SOURCE
            if hp_report["is_honeypot"]:
                self.logger.info(f"Pool's {pool_address} token is honeypot")
                return HandlePoolResponse.HONEYPOT
            if (
                hp_report["buy_tax"] > self.chain_parameter_config.max_tax
                or hp_report["sell_tax"] > self.chain_parameter_config.max_tax
            ):
                self.logger.info(
                    f"Pool {pool_address} taxes are above max tax: {hp_report['buy_tax']}, {hp_report['sell_tax']}"
                )
                return HandlePoolResponse.HIGH_TAX

        # Get Go+ Report and filter by it
        gp_report = self.go_plus.get_report_data(token)
        if gp_report is None:
            self.logger.info(f"Could not get Go+ Report for {pool_address}. Skipping")
            return HandlePoolResponse.ERROR
        if gp_report["is_honeypot"]:
            self.logger.info(f"Pool's {pool_address} token is honeypot")
            return HandlePoolResponse.HONEYPOT
        if gp_report["owner_change_balance"]:
            self.logger.info(f"Pool's {pool_address} token owner can change balance")
            return HandlePoolResponse.HONEYPOT
        if not gp_report["ownership_renounced"]:
            self.logger.info(f"Pool {pool_address} ownership not renounced")
            return HandlePoolResponse.OWNERSHIP_NOT_RENOUNCED
        if gp_report["is_mintable"]:
            self.logger.info(f"Pool {pool_address} is mintable")
            return HandlePoolResponse.MINTABLE
        if gp_report["holder_count"] < self.chain_parameter_config.min_holder_count:
            self.logger.info(
                f"Min holder count {pool_address} not met. Count: {gp_report['holder_count']}"
            )
            return HandlePoolResponse.LOW_HOLDER_COUNT
        non_locked_liq = 0
        for holder in gp_report["lp_holders"]:
            if holder["is_locked"] == 0:
                non_locked_liq += float(holder["percent"]) * 100
        if (
            non_locked_liq
            > self.chain_parameter_config.max_non_locked_liquidity_percentage
        ):
            self.logger.info(
                f"Non-locked liquidity for pool {pool_address} is above threshold. Non locked liq: {non_locked_liq:.2f} %"
            )
            return HandlePoolResponse.HIGH_NON_LOCKED_LIQ
        top_5_holders_supply_percentages = []
        for holder in gp_report["top_10_holders"]:
            if holder["is_contract"] == 1:
                continue
            if holder["address"].lower() in self.NON_HOLDER_ADDRESSES:
                continue
            top_5_holders_supply_percentages.append(float(holder["percent"]) * 100)
            if len(top_5_holders_supply_percentages) == 5:
                break
        top_5_holders_percentage_holding = sum(top_5_holders_supply_percentages)
        if (
            top_5_holders_percentage_holding
            > self.chain_parameter_config.max_holding_percentage_top_5_holders
        ):
            self.logger.info(
                f"Top 5 holders holding for pool {pool_address} above threshold, top 5: {top_5_holders_percentage_holding} %"
            )
            return HandlePoolResponse.TOP_5_HOLDERS_ABOVE_TH
        percentage_held_by_dev_wallets = (
            (gp_report["creator_balance"] + gp_report["owner_balance"]) / total_supply
        ) * 100
        if (
            percentage_held_by_dev_wallets
            > self.chain_parameter_config.max_percentage_held_by_dev_wallet
        ):
            self.logger.info(
                f"Dev wallets for pool {pool_address} holder more than max percentage allowed: {percentage_held_by_dev_wallets:.2f}"
            )
            return HandlePoolResponse.DEV_WALLET_HIGH_BALANCE

        # Get 7 days worth of swaps
        swaps_from_block = max(
            token_creation_block,
            at_block - ((86_400 * 7) // self.chain_config.BLOCK_SECONDS),
        )
        self.logger.info(
            f"Fetching all swaps logs for pool {pool_address} in range: {swaps_from_block} - {at_block}"
        )
        try:
            swaps_7d = self._get_all_swaps_for_pool_decoded(
                pool_address,
                swaps_from_block,
                at_block,
            )
        except Exception as e:
            self.logger.info(f"Faile to get all swaps for {pool_address}. Due to {e}")
            return HandlePoolResponse.ERROR

        # Calculate 24H USD Volume
        _24h_usd_volume = self._calculate_24h_usd_volume(
            at_block,
            base_token == token_0,
            base_token == self.chain_config.WETH_ADDRESS,
            swaps_7d,
        )
        if _24h_usd_volume < (
            mcap_usd
            * self.chain_parameter_config.min_24h_usd_volume_as_percentage_of_mcap
            / 100
        ):
            self.logger.info(
                f"Pool {pool_address} does not meet min 24H USD Volume: {_24h_usd_volume}"
            )
            return HandlePoolResponse.MIN_24H_VOLUME

        # Get analysis of transactions
        tx_analysis = self._get_tx_analysis(
            at_block,
            token == token_0,
            decimals,
            swaps_7d,
        )

        # Check if it passes tx_analysis condition
        h1_threshold = tx_analysis["1H"]["buy"]["avg"] + (
            tx_analysis["1H"]["buy"]["std"]
            * self.chain_parameter_config.std_multiple_for_outlier
        )
        if tx_analysis["1H"]["buy"]["outlier"] <= h1_threshold:
            self.logger.info(
                f"Pool's {pool_address} txs does not meet the outlier requirement: (outlier {tx_analysis['1H']['buy']['outlier']:.2f}), (th {h1_threshold:.2f})"
            )
            return HandlePoolResponse.NO_BUY_OUTLIER

        # Get additional data for alert message
        price_usd = self._calculate_price_usd(
            token == token_0,
            base_token == self.chain_config.WETH_ADDRESS,
            decimals,
            swaps_7d[-1],
        )
        secs_since_token_deployed = (
            at_block - token_creation_block
        ) * self.chain_config.BLOCK_SECONDS
        net_token_flow = self._calculate_net_token_flow(
            token == token_0,
            decimals,
            swaps_7d,
        )
        avg_trades_per_hour = self._calculate_avg_trades_per_hour(swaps_7d)

        # Calculate token USD prices, and block_timestamps once for both candlestick and holders profit analysis
        token_usd_prices = self._get_token_usd_prices_per_block(
            swaps_from_block,
            at_block,
            token == token_0,
            base_token == self.chain_config.WETH_ADDRESS,
            decimals,
            swaps_7d,
        )
        blocks_to_timestamps = self._get_timestamps_per_block(
            swaps_from_block, at_block
        )

        # Obtain candlestick data
        candlestick_data = self._get_candlestick_data(
            swaps_from_block,
            at_block,
            base_token == self.chain_config.WETH_ADDRESS,
            token == token_0,
            decimals,
            blocks_to_timestamps,
            swaps_7d,
            token_usd_prices,
        )

        # Get rest of data for alert
        top_holders = self._extract_top_holders_from_gp_report(
            gp_report["top_10_holders"]
        )
        dexes = list(set([dex["name"] for dex in gp_report["dexes"]]))
        transfers_7d = self._get_all_token_transfers_decoded(
            token,
            swaps_from_block,
            at_block,
        )
        repeat_buyer_vs_first_time_buyer_analysis = (
            self._get_repeat_vs_first_time_buyer_analysis(
                at_block,
                token == token_0,
                swaps_7d,
                transfers_7d,
            )
        )
        active_addresses_analysis = self._get_active_addresses_analysis(
            at_block,
            transfers_7d,
        )
        holders_in_profit_snapshots = self._get_holders_in_profit_snapshots(
            swaps_from_block,
            at_block,
            decimals,
            blocks_to_timestamps,
            transfers_7d,
            token_usd_prices,
        )
        top_holders_analysis = self._get_top_holders_analysis(
            top_holders,
            token,
            at_block,
        )

        # Check for botted coin behavior
        if self._detect_botted_coin_behavior(
            candlestick_data,
            holders_in_profit_snapshots,
            top_holders_analysis,
        ):
            self.logger.info(f"Pool {pool_address} exhibits botted coin behavior")
            self._add_pool_to_ignore(pool_address, at_block * 10**6)
            return HandlePoolResponse.BOTTED_COIN

        try:
            links = self.dex_screener.get_links(pool_address)
        except Exception as e:
            # NOTE: Adding this here while we try out DexScreener
            self.logger.error(f"DexScreener for pool {pool_address} failed due to: {e}")
            links = []

        # Send alert
        self.logger.info(f"Sending alert for pool {pool_address}")
        alert_text = self._send_alert(
            token_name=gp_report["name"],
            token_symbol=gp_report["symbol"],
            total_supply=total_supply,
            token_address=token,
            pool_address=pool_address,
            secs_since_token_deployed=secs_since_token_deployed,
            holder_count=gp_report["holder_count"],
            price_usd=price_usd,
            mcap_usd=mcap_usd,
            liquidity_usd=liquidity_usd,
            net_token_flow=net_token_flow,
            avg_trades_per_hour=avg_trades_per_hour,
            tx_analysis=tx_analysis,
            repeat_buyer_vs_first_time_buyer_analysis=repeat_buyer_vs_first_time_buyer_analysis,
            active_addresses_analysis=active_addresses_analysis,
            holders_in_profit_snapshots=holders_in_profit_snapshots,
            top_holders_analysis=top_holders_analysis,
            dexes=dexes,
            candlestick_data=candlestick_data,
            links=links,
        )
        self._add_pool_to_ignore(
            pool_address,
            at_block
            + (
                self.chain_parameter_config.ignore_token_after_alert_seconds
                // self.chain_config.BLOCK_SECONDS
            ),
        )
        self._store_alerted_token_data(
            token,
            pool_address,
            at_block,
            top_holders,
            alert_text,
            holders_in_profit_snapshots[-1]["holders_in_profit_percentage"],
        )
        return HandlePoolResponse.PASSED

    def _calculate_price_usd(
        self,
        token_is_token_0: bool,
        base_token_is_weth: bool,
        decimals: int,
        last_swap: SwapLog,
    ) -> float:
        amount_0 = max(last_swap.amount_0_in, last_swap.amount_0_out)
        amount_1 = max(last_swap.amount_1_in, last_swap.amount_1_out)
        price = amount_1 / amount_0 if token_is_token_0 else amount_0 / amount_1
        if base_token_is_weth:
            weth_usd_price = self.defi_llama.get_weth_usd_price()
            price_in_weth = price / (10 ** (18 - decimals))
            return price_in_weth * weth_usd_price
        return price / (10 ** (self.chain_config.USD_TOKEN_DECIMALS - decimals))

    def _calculate_net_token_flow(
        self,
        token_is_token_0: bool,
        token_decimals: int,
        swaps: list[SwapLog],
    ) -> int:
        net_token_flow = 0
        for swap in swaps:
            if token_is_token_0:
                net_token_flow -= swap.amount_0_in
                net_token_flow += swap.amount_0_out
            else:
                net_token_flow -= swap.amount_1_in
                net_token_flow += swap.amount_1_out
        net_token_flow //= 10**token_decimals
        return net_token_flow

    def _detect_botted_coin_behavior(
        self,
        candlestick_data: list[dict],
        holders_in_profit_snapshots: list[dict],
        top_holders_analysis: dict,
    ) -> bool:
        # Handle coins with limited candlestick data
        if len(candlestick_data) < self.chain_config.BOTTED_COINS_CANDLES_TO_USE:
            top_holder_data = top_holders_analysis["6H"][0]
            # If the top wallet has no buys but a sell, that's a flag
            if top_holder_data["buy_txs"] == 0 and top_holder_data["sell_txs"] > 0:
                return True
            # If the top wallet has only one buy and one sell, that's a flag
            if top_holder_data["buy_txs"] == 1 and top_holder_data["sell_txs"] == 1:
                return True
            return False

        candles_for_analyss = candlestick_data[
            -self.chain_config.BOTTED_COINS_CANDLES_TO_USE :
        ]

        # Check if any consecutive volumes differ by at least x%
        volumes = [c["volume"] for c in candles_for_analyss]
        volume_fluctuating = False
        for i in range(1, len(volumes)):
            if volumes[i - 1] > 0:  # Avoid division by zero
                change_percentage = ((volumes[i] / volumes[i - 1]) - 1) * 100
                if (
                    change_percentage
                    >= self.chain_config.BOTTED_COINS_VOLUME_FLUCTUATION_THRESHOLD_PERCENTAGE
                ):
                    volume_fluctuating = True
                    break
        volume_not_fluctuating = not volume_fluctuating

        # Check price trend
        close_prices = [c["close"] for c in candles_for_analyss]
        price_changes = [
            (close_prices[i] - close_prices[i - 1]) / close_prices[i - 1]
            for i in range(1, len(close_prices))
            if close_prices[i - 1] > 0
        ]
        if not price_changes:
            return False
        positive_changes = [c for c in price_changes if c > 0]
        upward_moves_count = len(positive_changes)
        has_at_least_n_upward_moves = (
            upward_moves_count >= self.chain_config.BOTTED_COINS_UPWARD_MOVES_THRESHOLD
        )

        # % of holders in profit must have fluctuated bt at least the threshold
        # during the observed time frame.
        # (Drop the first snapshots, as it is the initial state)
        holders_percentages_in_profit = [
            x["holders_in_profit_percentage"] for x in holders_in_profit_snapshots[1:]
        ]
        holders_in_profit_did_not_fluctuate_by_th = True
        for i in range(1, len(holders_percentages_in_profit)):
            fluctuation = abs(
                holders_percentages_in_profit[i] - holders_percentages_in_profit[i - 1]
            )
            if (
                fluctuation
                >= self.chain_config.BOTTED_COINS_HOLDERS_IN_PROFIT_FLUCTUATION_THRESHOLD
            ):
                holders_in_profit_did_not_fluctuate_by_th = False
                break

        # Botted behavior indicators
        conditions_met = sum(
            [
                volume_not_fluctuating,
                has_at_least_n_upward_moves,
                holders_in_profit_did_not_fluctuate_by_th,
            ]
        )
        return conditions_met >= 2

    def _calculate_avg_trades_per_hour(self, swaps: list[SwapLog]) -> float:
        swaps_start_block = swaps[0].block
        swaps_end_block = swaps[-1].block
        swaps_block_range = swaps_end_block - swaps_start_block
        hours_in_block_range = swaps_block_range / (
            3_600 // self.chain_config.BLOCK_SECONDS
        )
        return len(swaps) / hours_in_block_range

    def _get_tx_analysis(
        self,
        current_block: int,
        token_is_token_0: bool,
        token_decimals: int,
        swaps: list[SwapLog],
    ) -> dict:
        blocks_per_hour = 3600 // self.chain_config.BLOCK_SECONDS
        tracking = {
            "1H": {"mark_block": current_block - blocks_per_hour},
            "8H": {"mark_block": current_block - 8 * blocks_per_hour},
            "1D": {"mark_block": current_block - 24 * blocks_per_hour},
            "7D": {"mark_block": current_block - 7 * 24 * blocks_per_hour},
        }
        for tw in tracking:
            tracking[tw]["tx_buy_amounts"] = []
            tracking[tw]["tx_sell_amounts"] = []

        for swap in swaps:
            if token_is_token_0:
                # Buy
                if swap.amount_0_out > 0:
                    for tw in tracking:
                        if swap.block >= tracking[tw]["mark_block"]:
                            tracking[tw]["tx_buy_amounts"].append(swap.amount_0_out)
                # Sell
                else:
                    for tw in tracking:
                        if swap.block >= tracking[tw]["mark_block"]:
                            tracking[tw]["tx_sell_amounts"].append(swap.amount_0_in)
            else:
                # Buy
                if swap.amount_1_out > 0:
                    for tw in tracking:
                        if swap.block >= tracking[tw]["mark_block"]:
                            tracking[tw]["tx_buy_amounts"].append(swap.amount_1_out)
                # Sell
                else:
                    for tw in tracking:
                        if swap.block >= tracking[tw]["mark_block"]:
                            tracking[tw]["tx_sell_amounts"].append(swap.amount_1_in)

        analysis = {}
        for tw in tracking:
            analysis[tw] = {}
            for side in ["buy", "sell"]:
                key = f"tx_{side}_amounts"
                tx_count = len(tracking[tw][key])

                # No Txs, everything 0
                if tx_count == 0:
                    outlier = 0
                    avg = 0
                    std = 0

                # 1 Tx, STD = 0, Avg is outlier
                elif tx_count == 1:
                    outlier = tracking[tw][key][0]
                    avg = tracking[tw][key][0]
                    std = 0

                # 2 Txs, we have an outlier, avg is non-outlier, STD = 0
                elif tx_count == 2:
                    tracking[tw][key].sort()
                    outlier = tracking[tw][key][-1]
                    avg = tracking[tw][key][0]
                    std = 0

                # More than 2 Txs, we calculate correctly
                else:
                    tracking[tw][key].sort()
                    outlier = tracking[tw][key].pop(-1)
                    avg = statistics.mean(tracking[tw][key])
                    std = statistics.stdev(tracking[tw][key])

                analysis[tw][side] = {
                    "outlier": outlier / 10**token_decimals,
                    "avg": avg / 10**token_decimals,
                    "std": std / 10**token_decimals,
                    "txs": tx_count,
                }

        return analysis

    def _get_all_token_transfers_decoded(
        self,
        token: str,
        start_block: int,
        end_block: int,
    ) -> list[TransferLog]:
        retry_block_ranges = []

        def _process_batch(from_block: int, to_block: int) -> list[TransferLog]:
            try:
                logs = self.w3.eth.get_logs(
                    {
                        "address": token,
                        "topics": [Transfer.get_topic_str()],
                        "fromBlock": from_block,
                        "toBlock": to_block,
                    }
                )
                return [Transfer.decode_log(log) for log in logs]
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

        transfer_events = _process_batch(start_block, end_block)

        for _from_block, _to_block in retry_block_ranges:
            self.logger.info(f"Retrying block range {_from_block} - {_to_block}")
            retry_swap_events = self._get_all_token_transfers_decoded(
                token, _from_block, _to_block
            )
            transfer_events.extend(retry_swap_events)

        return sorted(transfer_events, key=lambda event: event.block)

    def _get_repeat_vs_first_time_buyer_analysis(
        self,
        current_block: int,
        token_is_token_0: bool,
        swaps_7d: list[SwapLog],
        transfers_7d: list[TransferLog],
    ) -> dict:
        # Add Transfers that belong to swap TXs
        transfers_by_tx_hash = {}
        for transfer in transfers_7d:
            if transfer.tx_hash not in transfers_by_tx_hash:
                transfers_by_tx_hash[transfer.tx_hash] = []
            transfers_by_tx_hash[transfer.tx_hash].append(transfer)

        # Determine buyers
        buyers = []
        for swap in swaps_7d:
            # Skips skims and syncs
            amount_0 = max(swap.amount_0_in, swap.amount_0_out)
            amount_1 = max(swap.amount_1_in, swap.amount_1_out)
            if amount_0 == 0 or amount_1 == 0:
                continue

            # Skip sell TXs
            if token_is_token_0 and swap.amount_0_out == 0:
                continue
            if not token_is_token_0 and swap.amount_1_out == 0:
                continue

            # Store address as last transfer's to
            transfers: list[TransferLog] = transfers_by_tx_hash.get(swap.tx_hash, [])
            transfers = sorted(transfers, key=lambda transfer: transfer.log_index)
            buyers.append({"address": transfers[-1].to, "block": swap.block})

        # Determine first time and repeat buyers
        blocks_per_hour = 3600 // self.chain_config.BLOCK_SECONDS
        tracking = {
            "1H": {"mark_block": current_block - blocks_per_hour},
            "8H": {"mark_block": current_block - 8 * blocks_per_hour},
            "1D": {"mark_block": current_block - 24 * blocks_per_hour},
            "7D": {"mark_block": current_block - 7 * 24 * blocks_per_hour},
        }
        for tw in tracking:
            tracking[tw]["buyer_buy_count"] = {}
            tracking[tw]["first_time_buyers"] = 0
            tracking[tw]["repeat_buyers"] = 0

        for buyer in buyers:
            for tw in tracking:
                if buyer["block"] >= tracking[tw]["mark_block"]:
                    if buyer["address"] not in tracking[tw]["buyer_buy_count"]:
                        tracking[tw]["buyer_buy_count"][buyer["address"]] = 0
                    tracking[tw]["buyer_buy_count"][buyer["address"]] += 1

        for tw in tracking:
            for buyer in tracking[tw]["buyer_buy_count"]:
                # If the buyer has bought more than once in current
                # time window or in the last 7D, he's a repeat buyer
                if (
                    tracking[tw]["buyer_buy_count"][buyer] > 1
                    or tracking["7D"]["buyer_buy_count"][buyer] > 1
                ):
                    tracking[tw]["repeat_buyers"] += 1
                else:
                    tracking[tw]["first_time_buyers"] += 1

            # Get rid of unnecessary keys
            del tracking[tw]["buyer_buy_count"]
            del tracking[tw]["mark_block"]

        return tracking

    def _get_active_addresses_analysis(
        self,
        current_block: int,
        transfers_7d: list[TransferLog],
    ) -> dict:
        blocks_in_period = (
            self.chain_parameter_config.active_addresses_hours * 3_600
        ) // self.chain_config.BLOCK_SECONDS
        first_period_from_block = current_block - blocks_in_period
        second_period_from_block = first_period_from_block - blocks_in_period

        # Use sets directly instead of lists to avoid duplicate addresses
        first_period_addresses = set()
        second_period_addresses = set()

        for t in transfers_7d:
            # Outside of period of interest
            if t.block < second_period_from_block:
                continue

            # In 1st period
            if t.block >= first_period_from_block:
                first_period_addresses.add(t.from_)
                first_period_addresses.add(t.to)
                continue

            # Between 1st and 2nd period
            second_period_addresses.add(t.from_)
            second_period_addresses.add(t.to)

        return {
            "hours": self.chain_parameter_config.active_addresses_hours,
            "first_period_active_addresses": len(first_period_addresses),
            "second_period_active_addresses": len(second_period_addresses),
        }

    def _get_prices_per_block_from_swaps(
        self,
        from_block: int,
        to_block: int,
        token_is_token_0: bool,
        base_token_is_weth: bool,
        decimals: int,
        swaps: list[SwapLog],
    ) -> dict[int, float]:
        price_at_block = {}
        first_block_in_swaps = None
        for swap in swaps:
            amount_0 = max(swap.amount_0_in, swap.amount_0_out)
            amount_1 = max(swap.amount_1_in, swap.amount_1_out)
            # Skips skims and syncs
            if amount_0 == 0 or amount_1 == 0:
                continue
            price = amount_1 / amount_0 if token_is_token_0 else amount_0 / amount_1
            if base_token_is_weth:
                price /= 10 ** (18 - decimals)
            else:
                price /= 10 ** (self.chain_config.USD_TOKEN_DECIMALS - decimals)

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

    @cached(cache=TTLCache(maxsize=50, ttl=600))
    def _get_timestamps_per_block(
        self,
        from_block: int,
        to_block: int,
    ) -> dict[int, int]:
        from_block_details = self.w3.eth.get_block(from_block)
        timestamp = from_block_details["timestamp"]
        block_to_timestamp = {}
        for block in range(from_block, to_block + 1):
            block_to_timestamp[block] = timestamp
            timestamp += self.chain_config.BLOCK_SECONDS
        return block_to_timestamp

    def _get_token_usd_prices_per_block(
        self,
        from_block: int,
        to_block: int,
        token_is_token_0: bool,
        base_token_is_weth: bool,
        decimals: int,
        swaps: list[SwapLog],
    ) -> dict[int, float]:
        if base_token_is_weth:
            self.logger.info(
                "Fetching USDC/WETH Swaps to calculate prices per block..."
            )
            weth_usd_swap_logs = self._get_all_swaps_for_pool_decoded(
                self.chain_config.USD_WETH_UNIV2_POOL_ADDRESS,
                from_block,
                to_block,
            )
            weth_usd_prices = self._get_prices_per_block_from_swaps(
                from_block,
                to_block,
                self.chain_config.WETH_IS_TOKEN_0_IN_UNIV2_POOL,
                False,
                18,
                weth_usd_swap_logs,
            )
            token_weth_prices = self._get_prices_per_block_from_swaps(
                from_block,
                to_block,
                token_is_token_0,
                base_token_is_weth,
                decimals,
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
                swaps,
            )

        return token_usd_prices

    def _get_ohlcv_start_block(
        self,
        blocks_to_timestamps: dict[int, int],
        from_block: int,
    ) -> int:
        from_block_timestamp = blocks_to_timestamps[from_block]
        ohlc_start_timestamp = (
            from_block_timestamp
            + (3600 - (from_block_timestamp % 3_600))
            + self.chain_config.BLOCK_SECONDS  # This makes sure we round UP into the correct block
        )
        return from_block + (
            (ohlc_start_timestamp - from_block_timestamp)
            // self.chain_config.BLOCK_SECONDS
        )

    def _get_candlestick_data(
        self,
        from_block: int,
        to_block: int,
        base_token_is_weth: bool,
        token_is_token_0: bool,
        decimals: int,
        blocks_to_timestamps: dict[int, int],
        swaps_7d: list[SwapLog],
        token_usd_prices: dict[int, float],
    ) -> list[dict]:
        # Get block volume
        block_to_volume = {}
        for swap in swaps_7d:
            if token_is_token_0:
                token_volume = swap.amount_0_in + swap.amount_0_out
            else:
                token_volume = swap.amount_1_in + swap.amount_1_out
            if base_token_is_weth:
                usd_volume = (token_volume / 10**decimals) * token_usd_prices[
                    swap.block
                ]
            else:
                usd_volume = (token_volume / 10**decimals) * token_usd_prices[
                    swap.block
                ]
            if swap.block not in block_to_volume:
                block_to_volume[swap.block] = 0.0

            block_to_volume[swap.block] += usd_volume

        # Aggregate block data into OHLCV
        ohlcv_start_block = self._get_ohlcv_start_block(
            blocks_to_timestamps,
            from_block,
        )
        candles = []
        blocks_in_an_hour = 3_600 // self.chain_config.BLOCK_SECONDS
        for start_block in range(ohlcv_start_block, to_block, blocks_in_an_hour):
            end_block = min(start_block + blocks_in_an_hour - 1, to_block)
            candle = {
                "timestamp": blocks_to_timestamps[start_block],
                "open": token_usd_prices[start_block],
                "high": token_usd_prices[start_block],
                "low": token_usd_prices[start_block],
                "volume": block_to_volume.get(start_block, 0.0),
            }
            for aggr_block in range(start_block + 1, end_block + 1):
                candle["volume"] += block_to_volume.get(aggr_block, 0.0)
                if token_usd_prices[aggr_block] < candle["low"]:
                    candle["low"] = token_usd_prices[aggr_block]
                if token_usd_prices[aggr_block] > candle["high"]:
                    candle["high"] = token_usd_prices[aggr_block]
            candle["close"] = token_usd_prices[aggr_block]

            candles.append(candle)

        return candles

    def _get_hourly_prices(
        self,
        token_is_token_0: bool,
        swaps: list[SwapLog],
    ) -> list[float]:
        prices = []
        blocks_per_hour = 3600 // self.chain_config.BLOCK_SECONDS
        next_block = swaps[-1].block

        # We reverse here in order to make sure we have the latest price included.
        # Which would be given by the very last swap
        for swap in reversed(swaps):
            if next_block > swap.block:
                continue

            if token_is_token_0:
                if swap.amount_0_out > 0:
                    price = swap.amount_1_in / swap.amount_0_out
                else:
                    price = swap.amount_1_out / swap.amount_0_in
            else:
                if swap.amount_1_out > 0:
                    price = swap.amount_0_in / swap.amount_1_out
                else:
                    price = swap.amount_0_out / swap.amount_1_in

            prices.append(price)
            next_block -= blocks_per_hour

        prices.reverse()
        return prices

    def _extract_top_holders_from_gp_report(
        self,
        gp_report_top_10_holders: list[dict],
    ) -> list[dict]:
        # NOTE: This returns at a max the top 5 holders that are not a contract or a burn address
        top_holders = []
        for holder in gp_report_top_10_holders:
            if holder["is_contract"] == 1:
                continue
            if holder["address"].lower() in self.NON_HOLDER_ADDRESSES:
                continue
            top_holders.append(holder)
            if len(top_holders) == 5:
                break
        return top_holders

    def _get_holder_specific_token_transfers_decoded(
        self,
        token: str,
        holder: str,
        start_block: int,
        end_block: int,
        holder_is_sender: bool,
    ) -> list[TransferLog]:
        retry_block_ranges = []

        def _process_batch(from_block: int, to_block: int) -> list[TransferLog]:
            try:
                if holder_is_sender:
                    topics = [
                        Transfer.get_topic_str(),
                        eth_abi.encode(["address"], [holder]),
                    ]
                else:
                    topics = [
                        Transfer.get_topic_str(),
                        None,
                        eth_abi.encode(["address"], [holder]),
                    ]
                logs = self.w3.eth.get_logs(
                    {
                        "address": token,
                        "topics": topics,
                        "fromBlock": from_block,
                        "toBlock": to_block,
                    }
                )
                return [Transfer.decode_log(log) for log in logs]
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

        transfer_events = _process_batch(start_block, end_block)

        for _from_block, _to_block in retry_block_ranges:
            self.logger.info(f"Retrying block range {_from_block} - {_to_block}")
            retry_swap_events = self._get_holder_specific_token_transfers_decoded(
                token,
                holder,
                _from_block,
                _to_block,
                holder_is_sender,
            )
            transfer_events.extend(retry_swap_events)

        return sorted(transfer_events, key=lambda event: event.block)

    def _get_holders_in_profit_snapshots(
        self,
        from_block: int,
        to_block: int,
        decimals: int,
        blocks_to_timestamps: dict[int, int],
        transfers_7d: list[TransferLog],
        token_usd_prices: dict[int, float],
    ) -> list[dict]:
        # Define snapshot blocks
        ohlcv_start_block = self._get_ohlcv_start_block(
            blocks_to_timestamps,
            from_block,
        )
        blocks_in_an_hour = 3_600 // self.chain_config.BLOCK_SECONDS
        snapshot_blocks = []
        for start_block in range(ohlcv_start_block, to_block, blocks_in_an_hour):
            end_block = min(start_block + blocks_in_an_hour - 1, to_block)
            snapshot_blocks.append((start_block, end_block))

        # Process transfers incrementally up to each snapshot point
        snapshots = []
        active_holders = {}
        next_snapshot_idx = 0
        for transfer in transfers_7d:
            # Process transfers until we reach the next snapshot
            while (
                next_snapshot_idx < len(snapshot_blocks)
                and transfer.block > snapshot_blocks[next_snapshot_idx][1]
            ):
                start_block, end_block = snapshot_blocks[next_snapshot_idx]

                # Count holders, and those in profit at this snapshot
                holders_count = 0
                profit_holders_count = 0
                for holder, data in active_holders.items():
                    if holder.lower() in self.NON_HOLDER_ADDRESSES:
                        continue
                    if data["balance"] > 0:
                        holders_count += 1
                        if token_usd_prices[end_block] > data["weighted_avg_price"]:
                            profit_holders_count += 1

                # Store snapshot
                profit_percentage = (
                    (profit_holders_count / holders_count) * 100
                    if holders_count > 0
                    else 0
                )
                snapshots.append(
                    {
                        "timestamp": blocks_to_timestamps[start_block],
                        "holders_in_profit_percentage": profit_percentage,
                    }
                )
                next_snapshot_idx += 1

                # If we've processed all snapshots, break
                if next_snapshot_idx >= len(snapshot_blocks):
                    break

            # If we've processed all snapshots, break
            if next_snapshot_idx >= len(snapshot_blocks):
                break

            # Skip zero transfers
            if transfer.value == 0:
                continue

            # Track recipient's token acquisition
            if transfer.to not in active_holders:
                active_holders[transfer.to] = {
                    "balance": 0,
                    "weighted_avg_price": 0.0,
                    "total_cost": 0.0,
                }

            # Calculate acquisition price using the price at this block
            transfer_value_normalized = transfer.value / (10**decimals)
            transfer_cost = transfer_value_normalized * token_usd_prices[transfer.block]

            # Update holder's weighted average entry price
            if active_holders[transfer.to]["balance"] + transfer_value_normalized > 0:
                active_holders[transfer.to]["total_cost"] += transfer_cost
                active_holders[transfer.to]["balance"] += transfer_value_normalized
                active_holders[transfer.to]["weighted_avg_price"] = (
                    active_holders[transfer.to]["total_cost"]
                    / active_holders[transfer.to]["balance"]
                )

            # Remove sender's tokens using average cost method
            if (
                transfer.from_ in active_holders
                and active_holders[transfer.from_]["balance"] > 0
            ):
                # Reduce balance
                if (
                    active_holders[transfer.from_]["balance"]
                    >= transfer_value_normalized
                ):
                    # Calculate proportion of cost being removed
                    cost_proportion = (
                        transfer_value_normalized
                        / active_holders[transfer.from_]["balance"]
                    ) * active_holders[transfer.from_]["total_cost"]
                    active_holders[transfer.from_]["total_cost"] -= cost_proportion
                    active_holders[transfer.from_]["balance"] -= (
                        transfer_value_normalized
                    )

                    # Update weighted average price if balance remains
                    if active_holders[transfer.from_]["balance"] > 0:
                        active_holders[transfer.from_]["weighted_avg_price"] = (
                            active_holders[transfer.from_]["total_cost"]
                            / active_holders[transfer.from_]["balance"]
                        )
                else:
                    # If sending more than balance (should not happen, but just in case)
                    active_holders[transfer.from_]["balance"] = 0
                    active_holders[transfer.from_]["total_cost"] = 0
                    active_holders[transfer.from_]["weighted_avg_price"] = 0.0

        # Create any remaining snapshots
        while next_snapshot_idx < len(snapshot_blocks):
            start_block, end_block = snapshot_blocks[next_snapshot_idx]

            # Count holders and those in profit at this snapshot
            holders_count = 0
            profit_holders_count = 0
            for holder, data in active_holders.items():
                if holder.lower() in self.NON_HOLDER_ADDRESSES:
                    continue
                if data["balance"] > 0:
                    holders_count += 1
                    if token_usd_prices[end_block] > data["weighted_avg_price"]:
                        profit_holders_count += 1

            profit_percentage = (
                (profit_holders_count / holders_count) * 100 if holders_count > 0 else 0
            )
            snapshots.append(
                {
                    "timestamp": blocks_to_timestamps[start_block],
                    "holders_in_profit_percentage": profit_percentage,
                }
            )
            next_snapshot_idx += 1

        return snapshots

    def _get_top_holders_analysis(
        self,
        top_holders: list[dict],
        token: str,
        current_block: int,
    ) -> dict:
        time_windows_mark_blocks = {
            "6H": current_block - ((60 * 60 * 6) // self.chain_config.BLOCK_SECONDS),
            "1D": current_block - (86_400 // self.chain_config.BLOCK_SECONDS),
        }
        top_holders_analysis = {}
        for tw in time_windows_mark_blocks:
            top_holders_analysis[tw] = []

        for holder_number, holder_data in enumerate(top_holders, 1):
            # Get holder transfers
            holder_out_transfers = self._get_holder_specific_token_transfers_decoded(
                token,
                holder_data["address"],
                time_windows_mark_blocks["1D"],
                current_block,
                True,
            )
            holder_in_transfers = self._get_holder_specific_token_transfers_decoded(
                token,
                holder_data["address"],
                time_windows_mark_blocks["1D"],
                current_block,
                False,
            )

            # Aggregate those transfers into time windows
            holder_stats = {}
            for tw in time_windows_mark_blocks:
                holder_stats[tw] = {
                    "holder_number": holder_number,
                    "buy_txs": 0,
                    "sell_txs": 0,
                }

            for in_transfer in holder_in_transfers:
                for tw in time_windows_mark_blocks:
                    if in_transfer.block >= time_windows_mark_blocks[tw]:
                        holder_stats[tw]["buy_txs"] += 1

            for out_transfer in holder_out_transfers:
                for tw in time_windows_mark_blocks:
                    if out_transfer.block >= time_windows_mark_blocks[tw]:
                        holder_stats[tw]["sell_txs"] += 1

            for tw in time_windows_mark_blocks:
                top_holders_analysis[tw].append(holder_stats[tw])

        return top_holders_analysis

    def _send_alert(
        self,
        token_name: str,
        token_symbol: str,
        total_supply: int,
        token_address: str,
        pool_address: str,
        secs_since_token_deployed: int,
        holder_count: int,
        price_usd: float,
        mcap_usd: float,
        liquidity_usd: float,
        net_token_flow: int,
        avg_trades_per_hour: float,
        tx_analysis: dict,
        repeat_buyer_vs_first_time_buyer_analysis: dict,
        active_addresses_analysis: dict,
        holders_in_profit_snapshots: list[dict],
        top_holders_analysis: dict,
        dexes: list[dict],
        candlestick_data: list[dict],
        links: list[dict],
    ) -> str:
        # Send Alert Token Info Message
        alert_text = tg_msg_templates.alert_message_text(
            chain_reference_name=self.chain_config.REFERENCE_NAME,
            token_name=token_name,
            token_symbol=token_symbol,
            total_supply=total_supply,
            token_address=token_address,
            pool_address=pool_address,
            secs_since_token_deployed=secs_since_token_deployed,
            holder_count=holder_count,
            price_usd=price_usd,
            mcap_usd=mcap_usd,
            liquidity_usd=liquidity_usd,
            net_token_flow=net_token_flow,
            avg_trades_per_hour=avg_trades_per_hour,
            dexes=dexes,
            links=links,
            active_addresses_analysis=active_addresses_analysis,
            top_holder_analysis=top_holders_analysis,
        )
        chart_path = os.path.join(
            self.chain_config.TEMP_DIR,
            f"{token_address}_price_chart.png",
        )
        days = (
            candlestick_data[-1]["timestamp"] - candlestick_data[0]["timestamp"]
        ) / 86400  # Convert seconds to days
        chart_title = f"Price Chart for {token_symbol} <b>({days:.1f} Days)</b>"
        chart.create_candlestick_chart(
            chart_title,
            chart_path,
            candlestick_data,
            holders_in_profit_snapshots,
        )
        with open(chart_path, "rb") as image:
            self.tg_bot.send_photo(
                self.chain_config.TG_SIGNALS_CHANNEL_ID,
                image,
                alert_text,
            )

        # Send TX Analysis message
        tx_analysis_text = tg_msg_templates.tx_analysis_text(tx_analysis)
        self.tg_bot.send_message(
            self.chain_config.TG_SIGNALS_CHANNEL_ID,
            tx_analysis_text,
        )

        # Send repeat buyers vs first time buyers message
        repeat_buyer_vs_first_time_buyer_analysis_text = (
            tg_msg_templates.repeat_buyer_vs_first_time_buyer_text(
                repeat_buyer_vs_first_time_buyer_analysis,
            )
        )
        self.tg_bot.send_message(
            self.chain_config.TG_SIGNALS_CHANNEL_ID,
            repeat_buyer_vs_first_time_buyer_analysis_text,
        )

        return (
            alert_text
            + "\n"
            + tx_analysis_text
            + "\n"
            + repeat_buyer_vs_first_time_buyer_analysis_text
        )

    def _store_alerted_token_data(
        self,
        token_address: str,
        pool_address: str,
        block: int,
        top_holders: list[dict],
        alert_text: str,
        holders_in_profit: float,
    ) -> None:
        # json data -> for system
        token_address = token_address.lower()
        top_holder_data = [
            {"address": holder["address"], "balance": float(holder["balance"])}
            for holder in top_holders
        ]
        data = {
            "address": token_address,
            "pool_address": pool_address,
            "block_alerted": block,
            "top_holders": top_holder_data,
            "config": self.chain_parameter_config.__dict__,
        }
        utils.save_json(
            data,
            os.path.join(self.chain_config.TOKENS_ALERTED_DIR, f"{token_address}.json"),
        )

        # Full data -> for admin
        now = datetime.now(timezone.utc)
        hour = now.strftime("%H:%M:%S UTC")
        date = now.strftime("%Y-%m-%d")
        full_data = (
            f"Time: {hour}\n"
            f"Date: {date}\n"
            f"Percentage of holders in profit at alert time: {holders_in_profit:.2f}%\n"
            f"{utils.strip_html_from_alert_text(alert_text)}"
        )
        utils.save_txt(
            full_data,
            os.path.join(
                self.chain_config.ALERTS_FULL_DATA_DIR,
                f"{int(time.time())}_{token_address}.txt",
            ),
        )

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
            self.logger.info(
                f"Running scan cycle with the following config: {self.chain_parameter_config}"
            )

            try:
                current_block = self.w3.eth.block_number
                from_block = current_block - (
                    self.chain_config.MAX_SECONDS_BETWEEN_SCANS
                    // self.chain_config.BLOCK_SECONDS
                )
                self.logger.info(
                    f"Running scan on block range: {from_block} - {current_block}"
                )

                # If BSC then split into 100 block calls since there's usually a lot of swaps in BSC
                if self.chain_config.REFERENCE_NAME == "BSC":
                    swap_logs = []
                    for _from_block in range(from_block, current_block, 100):
                        _to_block = min(_from_block + 100 - 1, current_block)
                        swap_logs.extend(self._get_swap_logs(_from_block, _to_block))
                else:
                    swap_logs = self._get_swap_logs(from_block, current_block)
                pools_of_interest = self._filter_pools_of_interest_by_log_count(
                    swap_logs
                )
                self.logger.info(f"Found {len(pools_of_interest)} pools of interest")
                scan_report = {}
                for pool in pools_of_interest:
                    try:
                        resp = self._handle_pool_of_interest(pool, current_block)
                    except Exception as e:
                        self.logger.error(
                            f"Failed to handle pool of interest {pool} due to: {e}"
                        )
                        self.logger.log_exception_stack_trace(e)
                        resp = HandlePoolResponse.ERROR

                    if resp not in scan_report:
                        scan_report[resp] = 0
                    scan_report[resp] += 1

                # Store scan report
                utils.save_json(
                    scan_report,
                    os.path.join(
                        self.chain_config.INDIVIDUAL_SCAN_REPORTS_DIR,
                        f"{from_block}.json",
                    ),
                )

            except Exception as e:
                self.logger.error(
                    f"Ran into the following error while executing scan: {e}"
                )
                self.logger.log_exception_stack_trace(e)
                time.sleep(self.SECONDS_TO_SLEEP_ON_ERROR)
                continue

            # Sleep till next execution time
            exec_secs = time.time() - start_time
            secs_to_sleep = (
                min(
                    self.chain_parameter_config.ignore_token_after_alert_seconds,
                    self.chain_config.MAX_SECONDS_BETWEEN_SCANS,
                )
                - exec_secs
            )
            self.logger.info(f"Finished cycle scan, sleeping for: {secs_to_sleep:.2f}")
            if secs_to_sleep > 0:
                time.sleep(secs_to_sleep)
