from dex_scanner import chart, Scanner

from config import BaseConfig, BscConfig, EthereumConfig, PolygonConfig


# WETH POOL Token has 18 Decimals (DINO)
POOL_ADDRESS = "0x6a77CDeC82EFf6A6A5D273F18C1c27CD3d71A588"
CHAIN_CONFIG = BaseConfig


# WBNB Pool Token has 18 Decimals (NClab)
POOL_ADDRESS = "0xFFCBDC14999117099dCf96Ea01ed1518F22928EA"
CHAIN_CONFIG = BscConfig

# WETH POOL Token has 18 Decimals (PEPE)
POOL_ADDRESS = "0xA43fe16908251ee70EF74718545e4FE6C5cCEc9f"
CHAIN_CONFIG = EthereumConfig

# WPOL Pool Token has 18 decimals (SAND)
POOL_ADDRESS = "0x369582d2010B6eD950B571F4101e3bB9b554876F"
CHAIN_CONFIG = PolygonConfig


if __name__ == "__main__":
    scanner = Scanner(CHAIN_CONFIG)

    pool_contract = scanner._get_pool_contract(POOL_ADDRESS)
    token_0 = pool_contract.functions.token0().call()
    token_1 = pool_contract.functions.token1().call()
    token, base_token = scanner._get_token_and_base_token(token_0, token_1)
    token_contract = scanner._get_token_contract(token)
    decimals = token_contract.functions.decimals().call()
    symbol = token_contract.functions.symbol().call()

    at_block = scanner.w3.eth.block_number
    swaps_from_block = at_block - ((86_400 * 7) // scanner.chain_config.BLOCK_SECONDS)
    swaps_7d = scanner._get_all_swaps_for_pool_decoded(
        POOL_ADDRESS,
        swaps_from_block,
        at_block,
    )
    token_usd_prices = scanner._get_token_usd_prices_per_block(
        swaps_from_block,
        at_block,
        token == token_0,
        base_token == scanner.chain_config.WETH_ADDRESS,
        decimals,
        swaps_7d,
    )
    blocks_to_timestamps = scanner._get_timestamps_per_block(swaps_from_block, at_block)
    candlestick_data = scanner._get_candlestick_data(
        swaps_from_block,
        at_block,
        base_token == scanner.chain_config.WETH_ADDRESS,
        token == token_0,
        decimals,
        blocks_to_timestamps,
        swaps_7d,
        token_usd_prices,
    )
    transfers_7d = scanner._get_all_token_transfers_decoded(
        token,
        swaps_from_block,
        at_block,
    )
    holders_in_profit_snapshots = scanner._get_holders_in_profit_snapshots(
        swaps_from_block,
        at_block,
        decimals,
        blocks_to_timestamps,
        transfers_7d,
        token_usd_prices,
    )
    days = (
        candlestick_data[-1]["timestamp"] - candlestick_data[0]["timestamp"]
    ) / 86400  # Convert seconds to days
    chart_title = f"Price Chart for {symbol} <b>({days:.1f} Days)</b>"
    chart.create_candlestick_chart(
        chart_title,
        "sample_chart.png",
        candlestick_data,
        holders_in_profit_snapshots,
    )
