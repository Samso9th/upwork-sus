from dex_scanner import SolanaScanner

from config import SolanaConfig


TOKEN_ADDRESS = "9S3YM1CE2WXYhPC2QDnHK55T6yGvhi6wUAiXodvJpump"


if __name__ == "__main__":
    scanner = SolanaScanner(SolanaConfig)

    token_metadata = scanner.moralis.get_token_metadata(TOKEN_ADDRESS)
    token_holder_stats = scanner.moralis.get_token_holder_stats(TOKEN_ADDRESS)

    token_pairs = scanner.moralis.get_token_pairs(TOKEN_ADDRESS)
    pool_address = ""
    price_usd = 0.0
    liquidity = 0.0
    for pair in token_pairs:
        if pair["exchangeName"] == "PumpSwap":
            pool_address = pair["pairAddress"]
            price_usd = float(pair["usdPrice"])
            liquidity = float(pair["liquidityUsd"])
            break

    token_analytics = scanner.moralis.get_token_analytics(TOKEN_ADDRESS)
    net_token_flow = (
        token_analytics["totalBuyVolume"]["24h"]
        - token_analytics["totalSellVolume"]["24h"]
    ) / price_usd
    avg_trades_per_hour = (
        token_analytics["totalBuys"]["24h"] + token_analytics["totalSells"]["24h"]
    ) / 24
    tx_analysis = scanner._get_tx_analysis(token_analytics)

    dexes = ["PumpSwap"]
    candlestick_data = scanner.moralis.get_24h_candlestick_data(pool_address)
    links = scanner.dex_screener.get_links(pool_address)

    # Send Message
    scanner._send_alert(
        token_name=token_metadata["name"],
        token_symbol=token_metadata["symbol"],
        total_supply=int(float(token_metadata["totalSupplyFormatted"])),
        token_address=TOKEN_ADDRESS,
        pool_address=pool_address,
        holder_count=token_holder_stats["totalHolders"],
        price_usd=price_usd,
        mcap_usd=float(token_metadata["fullyDilutedValue"]),
        liquidity_usd=liquidity,
        net_token_flow=net_token_flow,
        avg_trades_per_hour=avg_trades_per_hour,
        tx_analysis=tx_analysis,
        dexes=dexes,
        candlestick_data=candlestick_data,
        links=links,
    )
    print("Message sent")
