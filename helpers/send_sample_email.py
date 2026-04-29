from datetime import datetime, timedelta, timezone

from dex_scanner.reporting import send_scan_report_email

from config import Config, SUPPORTED_CHAINS_TO_CONFIG


RECEIVER_EMAIL = ""


if __name__ == "__main__":
    to_date = datetime.now(tz=timezone.utc)
    from_date = to_date - timedelta(days=7)
    calendar_week_number = to_date.isocalendar()[1]
    total_scanned_tokens = 1234343
    tokens_passed_layer_1 = 100
    tokens_alerts_sent = 54
    scan_fail_stats = [
        {"details": "Below minimum liquidity", "count": 1240, "threshold": 50_000},
        {"details": "Outside market cap range", "count": 1100, "threshold": 50_000},
        {
            "details": "Token hasnt been live for enough days",
            "count": 799,
            "threshold": 50_000,
        },
        {"details": "Token code is not open source", "count": 601, "threshold": 50_000},
        {"details": "Token is possibly a honeypot", "count": 535, "threshold": 50_000},
        {"details": "Token tax is too high", "count": 505, "threshold": 50_000},
        {
            "details": "Token ownership has not been renounced",
            "count": 100,
            "threshold": 50_000,
        },
        {"details": "Token is mintable", "count": 75, "threshold": 50_000},
        {
            "details": "Token does not have enough holders",
            "count": 88,
            "threshold": 50_000,
        },
        {
            "details": "Token has too much unlocked liquidity",
            "count": 77,
            "threshold": 50_000,
        },
        {
            "details": "Top 5 holders have too much of the total supply",
            "count": 120,
            "threshold": 50_000,
        },
        {
            "details": "Team owns too much of the total supply",
            "count": 207,
            "threshold": 50_000,
        },
        {"details": "24H volume is too low", "count": 199, "threshold": 50_000},
        {
            "details": "Buy transactions did not have a signficant outlier",
            "count": 89,
            "threshold": 50_000,
        },
    ]
    historical = [
        {
            "calendar_week": 10,
            "total_scanned": 100,
            "passed_layer_1": 58,
            "alerts_sent": 24,
        },
        {
            "calendar_week": 9,
            "total_scanned": 100,
            "passed_layer_1": 58,
            "alerts_sent": 24,
        },
        {
            "calendar_week": 8,
            "total_scanned": 100,
            "passed_layer_1": 58,
            "alerts_sent": 24,
        },
    ]

    chains_data = []
    for chain, chain_config in SUPPORTED_CHAINS_TO_CONFIG.items():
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

    send_scan_report_email(
        email_server=Config.EMAIL_SERVER,
        sender_email=Config.SENDER_EMAIL,
        sender_email_password=Config.SENDER_EMAIL_PASSWORD,
        receiver_email=RECEIVER_EMAIL,
        from_date=from_date.strftime("%d/%m/%Y"),
        to_date=to_date.strftime("%d/%m/%Y"),
        calendar_week_number=calendar_week_number,
        chains_data=chains_data,
    )
