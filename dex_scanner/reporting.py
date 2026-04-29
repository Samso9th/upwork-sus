import ssl
import smtplib
from email.message import EmailMessage
from jinja2 import Environment, PackageLoader, select_autoescape


env = Environment(loader=PackageLoader("dex_scanner"), autoescape=select_autoescape())


def send_scan_report_email(
    email_server: str,
    sender_email: str,
    sender_email_password: str,
    receiver_email: str,
    from_date: str,
    to_date: str,
    calendar_week_number: int,
    cryptos_performance_numbers: dict,
    alerts_performance: float,
    chains_data: list[dict],
) -> None:
    # Prepare Email Body
    template = env.get_template("report_email.html")
    msg_body = template.render(
        from_date=from_date,
        to_date=to_date,
        calendar_week_number=calendar_week_number,
        cryptos_performance_numbers=cryptos_performance_numbers,
        alerts_performance=alerts_performance,
        chains_data=chains_data,
    )

    # Create EmailMessage object
    msg = EmailMessage()
    msg["Subject"] = f"🔔 Signal Scanner Report – Weekly Wrap {from_date}-{to_date}📊💥"
    msg["From"] = sender_email
    msg["To"] = receiver_email
    msg.set_content(msg_body, subtype="html")

    # Send Email
    context = ssl.create_default_context()
    with smtplib.SMTP_SSL(email_server, context=context) as server:
        server.login(sender_email, sender_email_password)
        server.send_message(msg)
