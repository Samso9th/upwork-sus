import os
import time
import requests
from datetime import datetime, timedelta, timezone
from schedule import every, repeat, run_pending
from telebot import TeleBot

import utils
from dex_scanner import reporting, tg_msg_templates
from dex_scanner.external_clients import CoinMarketCap
from dex_scanner.logger import Logger
from dex_scanner.scan_responses import (
    HandlePoolResponse,
    IGNORABLE_REPORT_RESPONSES,
    DISPLAY_ORDER_FOR_FAIL_RESPONSES_ON_REPORT,
    FAIL_RESPONSE_TO_DETAIL_TEXT,
)

from config import Config, SUPPORTED_CHAINS_TO_CONFIG


logger = Logger("scheduled_reports", Config.LOGS_DIR)
cmc = CoinMarketCap(Config.COIN_MARKET_CAP_API_KEY)
tg_bot = TeleBot(Config.TG_BOT_TOKEN, parse_mode="HTML")


def _get_alerts_performance(tw: str = "1d") -> float:
    url = f"http://localhost:8000/chart_data?display=BASE,ETH,BSC,POL,SOL&tw={tw}"
    resp = requests.get(url)
    data = resp.json()
    return data["signals"][-1]["value"]


def _get_crypto_performance_numbers(tw: str = "24h") -> dict:
    majors = []
    minors = []
    key = "percent_change_" + tw
    resp = cmc.get_listings(Config.MARKET_REPORTS_MINORS_THRESHOLD)
    for coin in resp:
        if coin["id"] == 1:
            btc_change = coin["quote"]["USD"][key]
            continue
        if coin["quote"]["USD"]["market_cap"] >= Config.MARKET_REPORTS_MAJORS_THRESHOLD:
            majors.append(coin["quote"]["USD"][key])
        elif (
            coin["quote"]["USD"]["market_cap"] >= Config.MARKET_REPORTS_MINORS_THRESHOLD
        ):
            minors.append(coin["quote"]["USD"][key])

    return {
        "btc": btc_change,
        "majors": sum(majors) / len(majors) if majors else 0,
        "minors": sum(minors) / len(minors) if minors else 0,
    }


@repeat(every().day.at("05:00", "UTC"))
def send_daily_report() -> None:
    logger.info("Prepping daily report ...")

    try:
        alerts_performance = _get_alerts_performance("1d")
        crypto_perf_numbers = _get_crypto_performance_numbers("24h")
        tg_bot.send_message(
            Config.TG_SIGNALS_CHANNEL_ID,
            tg_msg_templates.performance_report(
                alerts_performance,
                crypto_perf_numbers["btc"],
                crypto_perf_numbers["majors"],
                crypto_perf_numbers["minors"],
            ),
        )

        logger.info("Daily report sent successfully")
    except Exception as e:
        logger.error(f"Daily report failed due to: {e}")
        logger.log_exception_stack_trace(e)


@repeat(every().friday.at("05:00", "UTC"))
def send_weekly_report() -> None:
    logger.info("Prepping weekly report ...")

    # Global Data for Reports
    to_date = datetime.now(tz=timezone.utc)
    from_date = to_date - timedelta(days=7)
    calendar_week_number = to_date.isocalendar()[1]

    # Data for historical reports
    week_of_month = utils.get_week_of_month(to_date)
    subdirs_to_load_historical_reports_from = [
        f"{to_date.year}/{to_date.month:02d}",
    ]
    for month in range(1, 3):
        month_date = to_date - timedelta(days=30 * month)
        subdirs_to_load_historical_reports_from.append(
            f"{month_date.year}/{month_date.month:02d}"
        )

    try:
        chains_data = []
        for chain, chain_config in SUPPORTED_CHAINS_TO_CONFIG.items():
            logger.info(f"Preparing data for chain: {chain}")

            # Prepare fail response to  config value
            chain_parameter_config = utils.load_chain_parameter_config(chain)
            fail_response_to_config_value = {
                HandlePoolResponse.MIN_LIQUIDITY: f"${chain_parameter_config['min_liquidity_in_usd']:,.0f}",
                HandlePoolResponse.MCAP_RANGE: f"${chain_parameter_config['min_mcap_in_usd']:,.0f}-${chain_parameter_config['max_mcap_in_usd']:,.0f}",
                HandlePoolResponse.TOP_5_HOLDERS_ABOVE_TH: f"{chain_parameter_config['max_holding_percentage_top_5_holders']}%",
                HandlePoolResponse.LOW_HOLDER_COUNT: str(
                    chain_parameter_config["min_holder_count"]
                ),
                HandlePoolResponse.MIN_24H_VOLUME: f"{chain_parameter_config['min_24h_usd_volume_as_percentage_of_mcap']}% of MCAP",
                HandlePoolResponse.NO_BUY_OUTLIER: f"{chain_parameter_config['std_multiple_for_outlier']} STD",
                HandlePoolResponse.BOTTED_COIN: "Consistent volume + upward price pattern",
            }
            if chain != "SOL":
                fail_response_to_config_value.update(
                    {
                        HandlePoolResponse.HIGH_TAX: f"{chain_parameter_config['max_tax']:.2f}%",
                        HandlePoolResponse.HIGH_NON_LOCKED_LIQ: f"{chain_parameter_config['max_non_locked_liquidity_percentage']}%",
                        HandlePoolResponse.DEV_WALLET_HIGH_BALANCE: f"{chain_parameter_config['max_percentage_held_by_dev_wallet']}%",
                        HandlePoolResponse.MIN_CREATION_BLOCKS: f"{int(chain_parameter_config['min_days_since_token_creation'])} days",
                    }
                )

            # Load, aggregate and delete all available reports
            logger.info("Aggregating scan stats for the week ...")
            scan_report_files = os.listdir(chain_config.INDIVIDUAL_SCAN_REPORTS_DIR)
            aggregated_scan_stats = {}
            for file in scan_report_files:
                filepath = os.path.join(chain_config.INDIVIDUAL_SCAN_REPORTS_DIR, file)
                report = utils.load_json(filepath)
                for handle_reponse_type, count in report.items():
                    if handle_reponse_type not in aggregated_scan_stats:
                        aggregated_scan_stats[handle_reponse_type] = 0
                    aggregated_scan_stats[handle_reponse_type] += count
                os.remove(filepath)
            logger.info(f"Aggregated scan stats for the week: {aggregated_scan_stats}")

            # Prep individual variables
            logger.info("Prepping individual report variables ...")
            total_scanned_tokens = 0
            tokens_alerts_sent = aggregated_scan_stats.get(HandlePoolResponse.PASSED, 0)
            tokens_passed_layer_1 = aggregated_scan_stats.get(
                HandlePoolResponse.NO_BUY_OUTLIER,
                0,
            )
            tokens_passed_layer_1 += tokens_alerts_sent
            for resp_type in aggregated_scan_stats:
                if resp_type in IGNORABLE_REPORT_RESPONSES:
                    continue
                total_scanned_tokens += aggregated_scan_stats[resp_type]
            logger.info(
                "Individual report variables, "
                f"total_tokens_scanned: {total_scanned_tokens}, "
                f"tokens_passed_layer_1: {tokens_passed_layer_1}, "
                f"tokens_alerts_sent: {tokens_alerts_sent}"
            )

            # Prep scan fail stats
            logger.info("Prepping scan fail stats ...")
            scan_fail_stats = []
            for fail_resp in DISPLAY_ORDER_FOR_FAIL_RESPONSES_ON_REPORT:
                scan_fail_stats.append(
                    {
                        "details": FAIL_RESPONSE_TO_DETAIL_TEXT[fail_resp],
                        "count": aggregated_scan_stats.get(fail_resp, 0),
                        "threshold": fail_response_to_config_value.get(
                            fail_resp,
                            "N/A",
                        ),
                    }
                )
            logger.info("Scan fail stats ready.")

            # Load historical scan reports
            logger.info("Loading historical scan reports")
            historical = []
            for subdir in subdirs_to_load_historical_reports_from:
                try:
                    historical_scan_report_files = os.listdir(
                        os.path.join(chain_config.HISTORICAL_SCAN_REPORTS_DIR, subdir)
                    )
                except FileNotFoundError:
                    continue
                for file in historical_scan_report_files:
                    hist_report = utils.load_json(
                        os.path.join(
                            chain_config.HISTORICAL_SCAN_REPORTS_DIR,
                            subdir,
                            file,
                        )
                    )
                    historical.append(hist_report)
            historical.sort(key=lambda x: x["calendar_week"])
            logger.info(f"Historical scan reports loaded: {len(historical)}")

            # Store current report
            current_hist_report = {
                "calendar_week": calendar_week_number,
                "total_scanned": total_scanned_tokens,
                "passed_layer_1": tokens_passed_layer_1,
                "alerts_sent": tokens_alerts_sent,
            }
            month_dir = os.path.join(
                chain_config.HISTORICAL_SCAN_REPORTS_DIR,
                str(to_date.year),
                f"{to_date.month:02d}",
            )
            os.makedirs(month_dir, exist_ok=True)
            current_hist_report_filepath = os.path.join(
                month_dir,
                f"{week_of_month}.json",
            )
            utils.save_json(current_hist_report, current_hist_report_filepath)

            # Append chain data
            chains_data.append(
                {
                    "chain_reference_name": chain_config.REFERENCE_NAME,
                    "total_scanned_tokens": total_scanned_tokens,
                    "tokens_passed_layer_1": tokens_passed_layer_1,
                    "tokens_alerts_sent": tokens_alerts_sent,
                    "scan_fail_stats": scan_fail_stats,
                    "historical": historical,
                }
            )

        # Send report
        cryptos_performance_numbers = _get_crypto_performance_numbers("7d")
        alerts_performance = _get_alerts_performance("1w")
        logger.info("Sending report ...")
        reporting.send_scan_report_email(
            email_server=Config.EMAIL_SERVER,
            sender_email=Config.SENDER_EMAIL,
            sender_email_password=Config.SENDER_EMAIL_PASSWORD,
            receiver_email=Config.RECEIVER_EMAIL,
            from_date=from_date.strftime("%d/%m/%Y"),
            to_date=to_date.strftime("%d/%m/%Y"),
            calendar_week_number=calendar_week_number,
            cryptos_performance_numbers=cryptos_performance_numbers,
            alerts_performance=alerts_performance,
            chains_data=chains_data,
        )
        logger.info("Weekly report sent successfully")

    except Exception as e:
        logger.error(f"Weekly report failed due to: {e}")
        logger.log_exception_stack_trace(e)


if __name__ == "__main__":
    while True:
        run_pending()
        time.sleep(10 * 60)
