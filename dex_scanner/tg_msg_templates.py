from datetime import timedelta


def _generate_link(label: str, url: str) -> str:
    return f"<a href='{url}'>{label}</a>"


def _get_bubblemaps_link(chain_reference_name: str, token_addr: str) -> str:
    return f"<a href='https://app.bubblemaps.io/{chain_reference_name.lower()}/token/{token_addr}'>Bubblemaps</a>"


def _get_dexscreener_link(chain_reference_name: str, pool_addr: str) -> str:
    if chain_reference_name == "ETH":
        chain_reference_name = "ethereum"
    if chain_reference_name == "POL":
        chain_reference_name = "polygon"
    if chain_reference_name == "SOL":
        chain_reference_name = "solana"
    return f"<a href='https://dexscreener.com/{chain_reference_name.lower()}/{pool_addr}'>Dexscreener</a>"


def _get_etherscan_link(chain_reference_name: str, addr: str) -> str:
    if chain_reference_name == "BASE":
        base_url = "basescan.org"
        display_name = "Basescan"
    elif chain_reference_name == "BSC":
        base_url = "bscscan.com"
        display_name = "Bscscan"
    elif chain_reference_name == "POL":
        base_url = "polygonscan.com"
        display_name = "Polygonscan"
    else:
        base_url = "etherscan.io"
        display_name = "Etherscan"
    return f"<a href='https://{base_url}/address/{addr}'>{display_name}</a>"


def _get_trade_now_link(chain_reference_name: str, token_addr: str) -> str:
    if chain_reference_name == "SOL":
        return f"<a href='https://swap.pump.fun/?output={token_addr}'>💵 TRADE NOW!</a>"
    if chain_reference_name == "BSC":
        return f"<a href='https://pancakeswap.finance/swap?outputCurrency={token_addr}'>💵 TRADE NOW!</a>"
    if chain_reference_name == "POL":
        return f"<a href='https://dapp.quickswap.exchange/swap/v2/ETH//{token_addr}'>💵 TRADE NOW!</a>"
    if chain_reference_name == "BASE":
        chain_id = "base"
    else:
        chain_id = "ethereum"
    return f"<a href='https://app.uniswap.org/swap?chain={chain_id}&outputCurrency={token_addr}'>💵 TRADE NOW!</a>"


def _convert_seconds_to_timedelta(seconds: int) -> str:
    delta = timedelta(seconds=seconds)
    days = delta.days
    hours, remainder = divmod(delta.seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    parts = []
    if days > 0:
        parts.append(f"{days}d")
    if hours > 0:
        parts.append(f"{hours}h")
    if minutes > 0:
        parts.append(f"{minutes}m")
    if seconds > 0 or not parts:
        parts.append(f"{seconds}s")
    return " ".join(parts)


def _prettify_number(num: float | int) -> str:
    DIGITS_TO_SHOW = 3

    # Calculate and format magnitude
    num = float(f"{num:.6g}")
    magnitude = 0
    while abs(num) >= 1000:
        magnitude += 1
        num /= 1000.0
    magnitudes = ["", "K", "M", "B", "T", "Q", "?"]
    magnitude_char = magnitudes[min(magnitude, len(magnitudes) - 1)]

    # Extract digits to show
    num_as_string = f"{num:f}"
    final_number = ""
    digit_count = 0
    for char in num_as_string:
        final_number += char
        if char != ".":
            digit_count += 1
        if digit_count == DIGITS_TO_SHOW:
            break

    return f"{final_number}{magnitude_char}"


def _round_usd_prices(num: float) -> str:
    num_as_str = f"{num:,.12f}"
    splitted = num_as_str.split(".")
    decimals = splitted[1]
    non_decimals = splitted[0]
    decimals_to_show = ""
    for digit in decimals:
        decimals_to_show += digit
        # Display at least 3 decimals
        if len(decimals_to_show) < 3:
            continue
        # If there is at least 1 non-decimal digit or we have displayed at least 2 non-zero decimals, stop
        if (
            len(non_decimals) > 1
            or non_decimals[0] != "0"
            or decimals_to_show[-3] != "0"
        ):
            break
        # Display at most 12 decimals
        if len(decimals_to_show) >= 12:
            return "&lt;0.000000000001"  # HTML entity for "<"
    return non_decimals + "." + decimals_to_show


def _format_number(number: int | float) -> str:
    return f"{number:,.0f}".replace(",", "‘")


def alert_message_text(
    chain_reference_name: str,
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
    dexes: list[dict],
    links: list[dict],
    active_addresses_analysis: dict,
    top_holder_analysis: dict,
) -> str:
    text = (
        "<u><b>Token Details</b></u>\n"
        f"├ <b>Chain:</b>  <code>{chain_reference_name}</code>\n"
        f"├ <b>Name:</b>  <code>{token_name}</code>\n"
        f"├ <b>Symbol:</b>  <code>{token_symbol}</code>\n"
        f"├ <b>Total Supply:</b>  <code>{_prettify_number(total_supply)}</code>\n"
        f"├ <b>Token Age:</b>  <code>{_convert_seconds_to_timedelta(secs_since_token_deployed)}</code>\n"
        f"├ <b>Holders:</b>  <code>{_prettify_number(holder_count)}</code>\n"
        f"├ <b>MCap:</b>  <code>${_prettify_number(mcap_usd)}</code>\n"
        f"├ <b>Liquidity:</b>  <code>${_prettify_number(liquidity_usd)}</code>\n"
        f"├ <b>Liq/Mcap Ratio:</b>  <code>{(liquidity_usd / mcap_usd) * 100:.2f}%</code>\n"
        f"└ <b>Dexes:</b>  <code>"
    )
    for dex in dexes:
        text += dex
        if dex != dexes[-1]:
            text += ","
        else:
            text += "</code>\n"
    text += (
        "\n"
        f"<b>Price:</b>  💲<code>{_round_usd_prices(price_usd)}</code>\n"
        "\n"
        "<u><b>Token Address</b></u>\n"
        f"<code>{token_address}</code>\n"
        "\n"
        "<u><b>Metrics</b></u>\n"
        f"├ <b>Avg. Trades Per Hour 7D:</b>  <code>{_format_number(avg_trades_per_hour)}</code>\n"
        f"├ <b>Net Token Flow 7D:</b>  <code>{_prettify_number(net_token_flow)}</code>\n"
        f"├ <b>Active Addrs. {active_addresses_analysis['hours']}H:</b>  <code>{_prettify_number(active_addresses_analysis['first_period_active_addresses'])}</code>\n"
        f"└ <b>Active Addrs. T-{active_addresses_analysis['hours']}H:</b>  <code>{_prettify_number(active_addresses_analysis['second_period_active_addresses'])}</code>\n"
        "\n"
    )

    text += "<u><b>Links</b></u>\n"
    for link in links:
        text += f"├ {_generate_link(link['label'].capitalize(), link['url'])}\n"
    text += (
        f"├ {_get_etherscan_link(chain_reference_name, token_address)}\n"
        f"├ {_get_dexscreener_link(chain_reference_name, pool_address)}\n"
        f"├ {_get_bubblemaps_link(chain_reference_name, token_address)}\n"
        f"└ {_get_trade_now_link(chain_reference_name, token_address)}\n"
    )

    # Top Holder analysis
    text += "\n🧠 <b>Smart Money</b> 🧠\n"
    top_holders_time_windows = ["6H", "1D"]
    for tw in top_holders_time_windows:
        text += f"<u><b>Top Wallets {tw}</b></u>\n"
        for top_holder in top_holder_analysis[tw]:
            joint = "└" if top_holder == top_holder_analysis[tw][-1] else "├"
            text += (
                f"{joint} #{top_holder['holder_number']}  "
                f"Buy txs: <code>{_format_number(top_holder['buy_txs'])}</code> || "
                f"Sell txs: <code>{_format_number(top_holder['sell_txs'])}</code>\n"
            )
        text += "\n"
    return text


def alert_message_solana_text(
    chain_reference_name: str,
    token_name: str,
    token_symbol: str,
    total_supply: int,
    token_address: str,
    pool_address: str,
    holder_count: int,
    price_usd: float,
    mcap_usd: float,
    liquidity_usd: float,
    net_token_flow: int,
    avg_trades_per_hour: float,
    dexes: list[dict],
    links: list[dict],
) -> str:
    text = (
        "<u><b>Token Details</b></u>\n"
        f"├ <b>Chain:</b>  <code>{chain_reference_name}</code>\n"
        f"├ <b>Name:</b>  <code>{token_name}</code>\n"
        f"├ <b>Symbol:</b>  <code>{token_symbol}</code>\n"
        f"├ <b>Total Supply:</b>  <code>{_prettify_number(total_supply)}</code>\n"
        f"├ <b>Holders:</b>  <code>{_prettify_number(holder_count)}</code>\n"
        f"├ <b>MCap:</b>  <code>${_prettify_number(mcap_usd)}</code>\n"
        f"├ <b>Liquidity:</b>  <code>${_prettify_number(liquidity_usd)}</code>\n"
        f"├ <b>Liq/Mcap Ratio:</b>  <code>{(liquidity_usd / mcap_usd) * 100:.2f}%</code>\n"
        f"└ <b>Dexes:</b>  <code>"
    )
    for dex in dexes:
        text += dex
        if dex != dexes[-1]:
            text += ","
        else:
            text += "</code>\n"
    text += (
        "\n"
        f"<b>Price:</b>  💲<code>{_round_usd_prices(price_usd)}</code>\n"
        "\n"
        "<u><b>Token Address</b></u>\n"
        f"<code>{token_address}</code>\n"
        "\n"
        "<u><b>Metrics</b></u>\n"
        f"├ <b>Avg. Trades Per Hour 24H:</b>  <code>{_format_number(avg_trades_per_hour)}</code>\n"
        f"└ <b>Net Token Flow 24H:</b>  <code>{_prettify_number(net_token_flow)}</code>\n"
        "\n"
    )

    text += "<u><b>Links</b></u>\n"
    for link in links:
        text += f"├ {_generate_link(link['label'].capitalize(), link['url'])}\n"
    text += (
        f"├ {_get_dexscreener_link(chain_reference_name, pool_address)}\n"
        f"├ {_get_bubblemaps_link(chain_reference_name, token_address)}\n"
        f"└ {_get_trade_now_link(chain_reference_name, token_address)}\n"
    )
    return text


def tx_analysis_text(analysis: dict) -> str:
    # NOTE: These are declared this way to guarantee ordering
    analysis_time_windows = ["1H", "8H", "1D", "7D"]
    text = "🔄 <b>Transaction Analysis</b> 🔄\n\n"
    for tw in analysis_time_windows:
        text += (
            f"<u><b>{tw} Transaction Analysis</b></u>\n"
            f"├ <b>BUY Outlier:</b> <code>{_prettify_number(analysis[tw]['buy']['outlier'])}</code>\n"
            f"├ <b>BUY Avg:</b> <code>{_prettify_number(analysis[tw]['buy']['avg'])}</code>\n"
            f"├ <b>BUY StDev:</b> <code>{_prettify_number(analysis[tw]['buy']['std'])}</code>\n"
            f"├ <b>BUY Wallets:</b> <i>{_format_number(analysis[tw]['buy']['txs'])}</i>\n"
            f"├ <b>SELL Outlier:</b> <code>{_prettify_number(analysis[tw]['sell']['outlier'])}</code>\n"
            f"├ <b>SELL Avg:</b> <code>{_prettify_number(analysis[tw]['sell']['avg'])}</code>\n"
            f"├ <b>SELL StDev:</b> <code>{_prettify_number(analysis[tw]['sell']['std'])}</code>\n"
            f"└ <b>SELL Wallets:</b> <i>{_format_number(analysis[tw]['sell']['txs'])}</i>\n"
            "\n"
        )
    return text


def tx_analysis_solana_text(analysis: dict) -> str:
    # NOTE: These are declared this way to guarantee ordering
    analysis_time_windows = ["5M", "1H", "6H", "24H"]
    text = "🔄 <b>Transaction Analysis</b> 🔄\n\n"
    for tw in analysis_time_windows:
        text += (
            f"<u><b>{tw} Transaction Analysis</b></u>\n"
            f"├ <b>BUY Avg:</b> <code>{_prettify_number(analysis[tw]['buy']['avg'])}</code>\n"
            f"├ <b>BUY TXs:</b> <i>{_format_number(analysis[tw]['buy']['txs'])}</i>\n"
            f"├ <b>BUY Wallets:</b> <i>{_format_number(analysis[tw]['buy']['wallets'])}</i>\n"
            f"├ <b>SELL Avg:</b> <code>{_prettify_number(analysis[tw]['sell']['avg'])}</code>\n"
            f"├ <b>SELL TXs:</b> <code>{_prettify_number(analysis[tw]['sell']['txs'])}</code>\n"
            f"└ <b>SELL Wallets:</b> <i>{_format_number(analysis[tw]['sell']['wallets'])}</i>\n"
            "\n"
        )
    return text


def repeat_buyer_vs_first_time_buyer_text(analysis: dict) -> str:
    # NOTE: These are declared this way to guarantee ordering
    analysis_time_windows = ["1H", "8H", "1D", "7D"]
    text = "💰 <b>First Time Vs Repeat Buyers</b> 💰\n\n"
    for tw in analysis_time_windows:
        text += (
            f"<u><b>{tw}</b></u>\n"
            f"├ <b>First Time Buyers:</b> <code>{_format_number(analysis[tw]['first_time_buyers'])}</code>\n"
            f"└ <b>Repeat Buyers:</b> <code>{_format_number(analysis[tw]['repeat_buyers'])}</code>\n"
        )
    return text


def top_holder_balance_change_alert(
    chain_reference_name: str,
    token_name: str,
    token_symbol: str,
    token_address: str,
    pool_address: str,
    holders_that_sold: list[dict],
) -> str:
    text = (
        "🚩 <b>Top Holder(s) Sold</b> 🚩\n"
        "\n"
        "<u><b>Token Details</b></u>\n"
        f"├ <b>Chain:</b>  <code>{chain_reference_name}</code>\n"
        f"├ <b>Name:</b>  <code>{token_name}</code>\n"
        f"└ <b>Symbol:</b>  <code>{token_symbol}</code>\n"
        "\n"
        "<u><b>Token Address</b></u>\n"
        f"<code>{token_address}</code>\n"
        f"{_get_dexscreener_link(chain_reference_name, pool_address)}\n"
        "\n"
        "<u><b>Holders That Sold</b></u>\n"
    )
    for holder in holders_that_sold:
        joint = "└" if holder == holders_that_sold[-1] else "├"
        text += (
            f"{joint} #{holder['holder_number']} "
            f"Prev. Balance: <code>{_prettify_number(holder['prev_balance'])}</code> | "
            f"New Balance: <code>{_prettify_number(holder['new_balance'])}</code>\n"
        )

    return text


def volume_spike_alert(
    chain_reference_name: str,
    token_name: str,
    token_symbol: str,
    token_address: str,
    pool_address: str,
    price_up: bool,
) -> str:
    text = (
        "📈 <b>Volume Spike Divergence</b> 📈\n"
        "\n"
        "<u><b>Token Details</b></u>\n"
        f"├ <b>Chain:</b>  <code>{chain_reference_name}</code>\n"
        f"├ <b>Name:</b>  <code>{token_name}</code>\n"
        f"└ <b>Symbol:</b>  <code>{token_symbol}</code>\n"
        "\n"
        "<u><b>Token Address</b></u>\n"
        f"<code>{token_address}</code>\n"
        f"{_get_dexscreener_link(chain_reference_name, pool_address)}\n"
        "\n"
    )
    if price_up:
        text += "<b>High Volume: Price Up</b>"
    else:
        text += "<b>High Volume: No move/Price down</b>"

    return text


def performance_report(
    alerts_change: float,
    btc_change: float,
    majors_change: float,
    minors_change: float,
) -> str:
    return (
        "📊 <b>Market Pulse last 24h</b> 📊\n"
        "\n"
        f"├ <b>Filter Tokens:</b> <code>{alerts_change:.2f}%</code>\n"
        f"├ <b>BTC:</b> <code>{btc_change:.2f}%</code>\n"
        f"├ <b>Mid Cap Coins:</b> <code>{majors_change:.2f}%</code>\n"
        f"└ <b>Small Cap Coins:</b> <code>{minors_change:.2f}%</code>\n"
    )
