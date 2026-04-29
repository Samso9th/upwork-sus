from dex_scanner import Scanner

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

    # Get all metrics needed
    pool_contract = scanner._get_pool_contract(POOL_ADDRESS)
    token_0 = pool_contract.functions.token0().call()
    token_1 = pool_contract.functions.token1().call()
    token, base_token = scanner._get_token_and_base_token(token_0, token_1)
    reserves = pool_contract.functions.getReserves().call()
    liquidity_usd = scanner._calculate_liquidity_usd(
        base_token == token_0,
        base_token == scanner.chain_config.WETH_ADDRESS,
        reserves,
    )
    token_contract = scanner._get_token_contract(token)
    decimals = token_contract.functions.decimals().call()
    total_supply = token_contract.functions.totalSupply().call()
    total_supply /= 10**decimals
    mcap_usd = scanner._calculate_mcap_usd(
        token == token_0,
        base_token == scanner.chain_config.WETH_ADDRESS,
        reserves,
        decimals,
        total_supply,
    )
    token_creation_block = scanner.etherscan.get_contract_creation_block(token)
    gp_report = scanner.go_plus.get_report_data(token)
    at_block = scanner.w3.eth.block_number
    swaps_from_block = max(
        token_creation_block,
        at_block - ((86_400 * 7) // scanner.chain_config.BLOCK_SECONDS),
    )
    swaps_7d = scanner._get_all_swaps_for_pool_decoded(
        POOL_ADDRESS,
        swaps_from_block,
        at_block,
    )
    price_usd = scanner._calculate_price_usd(
        token == token_0,
        base_token == scanner.chain_config.WETH_ADDRESS,
        decimals,
        swaps_7d[-1],
    )
    tx_analysis = scanner._get_tx_analysis(
        at_block,
        token == token_0,
        decimals,
        swaps_7d,
    )
    secs_since_token_deployed = (
        at_block - token_creation_block
    ) * scanner.chain_config.BLOCK_SECONDS
    net_token_flow = scanner._calculate_net_token_flow(
        token == token_0,
        decimals,
        swaps_7d,
    )
    avg_trades_per_hour = scanner._calculate_avg_trades_per_hour(swaps_7d)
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
    top_holders = scanner._extract_top_holders_from_gp_report(
        gp_report["top_10_holders"]
    )
    dexes = list(set([dex["name"] for dex in gp_report["dexes"]]))
    links = scanner.dex_screener.get_links(POOL_ADDRESS)
    transfers_7d = scanner._get_all_token_transfers_decoded(
        token,
        swaps_from_block,
        at_block,
    )
    repeat_buyer_vs_first_time_buyer_analysis = (
        scanner._get_repeat_vs_first_time_buyer_analysis(
            at_block,
            token == token_0,
            swaps_7d,
            transfers_7d,
        )
    )
    active_addresses_analysis = scanner._get_active_addresses_analysis(
        at_block,
        transfers_7d,
    )
    holders_in_profit_snapshots = scanner._get_holders_in_profit_snapshots(
        swaps_from_block,
        at_block,
        decimals,
        blocks_to_timestamps,
        transfers_7d,
        token_usd_prices,
    )
    top_holders_analysis = scanner._get_top_holders_analysis(
        top_holders,
        token,
        at_block,
    )

    # Send Message
    scanner._send_alert(
        token_name=gp_report["name"],
        token_symbol=gp_report["symbol"],
        total_supply=total_supply,
        token_address=token,
        pool_address=POOL_ADDRESS,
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
    print("Message sent")
