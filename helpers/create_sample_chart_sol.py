from dex_scanner import chart, SolanaScanner

from config import SolanaConfig


TOKEN_ADDRESS = "9S3YM1CE2WXYhPC2QDnHK55T6yGvhi6wUAiXodvJpump"
POOL_ADDRESS = "9tixfhqGJinfJnqi5zogBRW9z2xiLo5pTqsDoxkJqH3s"


if __name__ == "__main__":
    scanner = SolanaScanner(SolanaConfig)

    token_metadata = scanner.moralis.get_token_metadata(TOKEN_ADDRESS)
    candlestick_data = scanner.moralis.get_24h_candlestick_data(POOL_ADDRESS)
    hours = (
        candlestick_data[-1]["timestamp"] - candlestick_data[0]["timestamp"]
    ) / 3600
    chart_title = (
        f"Price Chart for {token_metadata['symbol']} <b>(Last {hours:.1f}H)</b>"
    )
    chart.create_candlestick_chart(
        chart_title,
        "sample_chart.png",
        candlestick_data,
    )
