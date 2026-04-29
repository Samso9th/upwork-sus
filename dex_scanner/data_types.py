import dataclasses


@dataclasses.dataclass
class ChainParameterConfig:
    min_swaps_for_pool_of_interest: int
    min_liquidity_in_usd: float
    min_mcap_in_usd: float
    max_mcap_in_usd: float
    max_tax: float
    max_non_locked_liquidity_percentage: float
    max_holding_percentage_top_5_holders: float
    max_percentage_held_by_dev_wallet: float
    min_holder_count: int
    min_days_since_token_creation: int
    min_days_since_trading_started: int
    min_24h_usd_volume_as_percentage_of_mcap: float
    active_addresses_hours: int
    std_multiple_for_outlier: float
    top_holder_min_sell_percentage_of_balance: float
    volume_spike_multiplier: float
    volume_spike_min_price_change_percentage: float
    ignore_token_after_alert_seconds: int


@dataclasses.dataclass
class SolanaChainParameterConfig:
    min_liquidity_in_usd: float
    min_mcap_in_usd: float
    max_mcap_in_usd: float
    max_holding_percentage_top_5_holders: float
    min_holder_count: int
    min_24h_usd_volume_as_percentage_of_mcap: float
    std_multiple_for_outlier: float
    top_holder_min_sell_percentage_of_balance: float
    volume_spike_multiplier: float
    volume_spike_min_price_change_percentage: float
    ignore_token_after_alert_seconds: int


@dataclasses.dataclass
class SwapLog:
    amount_0_in: int
    amount_1_in: int
    amount_0_out: int
    amount_1_out: int
    tx_hash: str
    block: int


@dataclasses.dataclass
class TransferLog:
    from_: str
    to: str
    value: int
    tx_hash: str
    log_index: int
    block: int
