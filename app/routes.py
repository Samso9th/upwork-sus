import base64
import io
import os
import qrcode
import sqlalchemy as sa
from flask import (
    flash,
    jsonify,
    make_response,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import current_user, login_required, login_user, logout_user
from urllib.parse import urlsplit

import utils
from app import app, db
from app.forms import (
    ChartConfigForm,
    ConfigForm,
    LoginForm,
    SolanaConfigForm,
    TwoFactorForm,
    TwoFactorSetupForm,
    DisableTwoFactorForm,
)
from app.models import User

from config import SUPPORTED_CHAINS_TO_CONFIG


@app.route("/", methods=["GET", "POST"])
@app.route("/index", methods=["GET", "POST"])
@login_required
def index():
    chain = request.args.get("chain")
    if chain not in SUPPORTED_CHAINS_TO_CONFIG:
        chain = list(SUPPORTED_CHAINS_TO_CONFIG.keys())[0]

    chain_config = utils.load_chain_parameter_config(chain)

    # Convert ignore token time from seconds to value and multiplier for the form
    ignore_token_time_value, ignore_token_time_multiplier = (
        utils.convert_seconds_to_time(chain_config["ignore_token_after_alert_seconds"])
    )
    chain_config["ignore_token_time_value"] = ignore_token_time_value
    chain_config["ignore_token_time_multiplier"] = ignore_token_time_multiplier

    if chain == "SOL":
        form = SolanaConfigForm(**chain_config)
    else:
        form = ConfigForm(**chain_config)
    if form.validate_on_submit():
        if form.min_mcap_in_usd.data >= form.max_mcap_in_usd.data:
            flash("Min Mcap USD cannot be greater than or equal to Max Mcap USD")
        else:
            new_config = {
                field: form._fields[field].data
                for field in form._fields
                if field
                not in [
                    "ignore_token_time_value",
                    "ignore_token_time_multiplier",
                    "submit",
                    "csrf_token",
                ]
            }

            # Convert ignore token time form values to seconds and store in config
            ignore_seconds = utils.convert_time_to_seconds(
                form.ignore_token_time_value.data,
                form.ignore_token_time_multiplier.data,
            )
            new_config["ignore_token_after_alert_seconds"] = ignore_seconds

            utils.save_chain_parameter_config(chain, new_config)
            flash(f"{chain.capitalize()} config updated successfully")

    return render_template("index.html", chain=chain, form=form)


@app.route("/chart_config", methods=["GET", "POST"])
@login_required
def chart_config():
    chain = request.args.get("chain")
    if chain not in SUPPORTED_CHAINS_TO_CONFIG:
        chain = "ETH"

    form = ChartConfigForm(**utils.load_chain_chart_config(chain))
    if form.validate_on_submit():
        utils.save_chain_chart_config(
            chain,
            {
                "time_window": form.time_window.data,
                "stop_loss": form.stop_loss.data,
            },
        )
        flash(f"{chain.capitalize()} chart configuration updated successfully")

    return render_template(
        "chart_config.html",
        form=form,
        chain=chain,
        chains=SUPPORTED_CHAINS_TO_CONFIG,
    )


@app.route("/chart")
@login_required
def chart():
    return render_template("chart.html")


@app.route("/chart_data")
def chart_data():
    # Pre-load BTC data to get the last timestamp
    btc_data = utils.load_json(
        os.path.join(
            SUPPORTED_CHAINS_TO_CONFIG["ETH"].CHAIN_DIR,
            "wbtc_usd_price_data.json",
        )
    )
    last_timestamp = btc_data[-1]["timestamp"]

    # Prep time window calculatalion parameters
    time_window = request.args.get("tw", "all")
    time_window_to_seconds = {
        "1d": 24 * 60 * 60,
        "1w": 7 * 24 * 60 * 60,
        "1m": 30 * 24 * 60 * 60,
        "1y": 365 * 24 * 60 * 60,
    }

    # Load all the price change data for the requested chains
    to_display = request.args.get("display")
    to_display = to_display.split(",") if to_display else []
    assets = {}
    for chain in to_display:
        if chain not in SUPPORTED_CHAINS_TO_CONFIG:
            continue
        for file in os.listdir(
            SUPPORTED_CHAINS_TO_CONFIG[chain].TOKENS_ALERTED_PRICE_DATA_DIR
        ):
            if file.endswith(".json"):
                data = utils.load_json(
                    os.path.join(
                        SUPPORTED_CHAINS_TO_CONFIG[chain].TOKENS_ALERTED_PRICE_DATA_DIR,
                        file,
                    )
                )
                if data:
                    asset = file.split(".")[0]
                    assets[chain + "_" + asset] = data

    # Create a composite chart of all the signals
    # If there are no assets or no-chain was passed, we will return an empty chart
    if assets:
        # Load chains chart config
        chain_to_seconds_to_display_per_signal = {}
        chain_stop_loss = {}
        for chain in to_display:
            if chain not in SUPPORTED_CHAINS_TO_CONFIG:
                continue
            chart_config_chain = utils.load_chain_chart_config(chain)
            chain_stop_loss[chain] = chart_config_chain["stop_loss"]
            if chart_config_chain["time_window"] == "1H":
                chain_to_seconds_to_display_per_signal[chain] = 60 * 60
            elif chart_config_chain["time_window"] == "2H":
                chain_to_seconds_to_display_per_signal[chain] = 2 * 60 * 60
            elif chart_config_chain["time_window"] == "4H":
                chain_to_seconds_to_display_per_signal[chain] = 4 * 60 * 60
            else:
                chain_to_seconds_to_display_per_signal[chain] = 8 * 60 * 60

        dicts_conversion = []
        for _asset, data in assets.items():
            _dict = {}
            _chain = _asset.split("_")[0]
            _last_timestamp = (
                data[0]["timestamp"] + chain_to_seconds_to_display_per_signal[_chain]
            )
            peak_value = None
            rolling_value = 0.0
            for data_point in data:
                # Break as soon as we reach the last timestamp
                if data_point["timestamp"] > _last_timestamp:
                    break

                # Ignore extreme outliers, this is mainly caused by illiquid assets
                if data_point["change"] > 100:
                    _dict[data_point["timestamp"]] = 0.0
                    continue

                # Update the peak value and current value to calcualte the drawdown
                rolling_value += data_point["change"]
                if peak_value is None:
                    peak_value = rolling_value
                if rolling_value > peak_value:
                    peak_value = rolling_value
                drawdown = rolling_value - peak_value

                # Check if the drawdown exceeds the stop loss for the chain
                if drawdown <= chain_stop_loss[_chain]:
                    _dict[data_point["timestamp"]] = max(
                        data_point["change"],
                        chain_stop_loss[_chain],
                    )
                    break

                # No special condition met, store the change
                _dict[data_point["timestamp"]] = data_point["change"]

            dicts_conversion.append(_dict)

        # Determin the fist timestamp based on the time window and available signals
        first_timestamp = max(
            min([x[0]["timestamp"] for x in assets.values()]),
            SUPPORTED_CHAINS_TO_CONFIG["ETH"].ALERTS_CHART_DISPLAY_FROM_TIMESTAMP,
        )
        if time_window != "all":
            first_timestamp = max(
                last_timestamp - time_window_to_seconds[time_window],
                first_timestamp,
            )

        # Create the alerts composite chart
        signals_chart = [{"time": first_timestamp, "value": 0.0}]
        prev_change = 0
        for ts in range(first_timestamp + 300, last_timestamp, 300):
            change = 0
            for asset_data in dicts_conversion:
                if ts in asset_data:
                    change += asset_data[ts]
            prev_change += change
            signals_chart.append({"time": ts, "value": prev_change})
    else:
        signals_chart = []
        first_timestamp = max(
            btc_data[0]["timestamp"],
            SUPPORTED_CHAINS_TO_CONFIG["ETH"].ALERTS_CHART_DISPLAY_FROM_TIMESTAMP,
        )
        if time_window != "all":
            first_timestamp = max(
                last_timestamp - time_window_to_seconds[time_window],
                first_timestamp,
            )

    # Load BTC chart data
    if "bitcoin" in to_display:
        btc_data = {x["timestamp"]: x["change"] for x in btc_data}
        btc_chart = [{"time": first_timestamp, "value": 0.0}]
        prev_change = 0
        for ts in range(first_timestamp + 300, last_timestamp, 300):
            change = 0
            if ts in btc_data:
                change = btc_data[ts]
            # Handle extreme outliers due to low liquidity data
            if abs(change) > 10:
                change = 0
            prev_change += change
            btc_chart.append({"time": ts, "value": prev_change})
    else:
        btc_chart = []

    # Load ETH chart data
    if "ethereum" in to_display:
        eth_data = utils.load_json(
            os.path.join(
                SUPPORTED_CHAINS_TO_CONFIG["ETH"].CHAIN_DIR,
                "weth_usd_price_data.json",
            )
        )
        eth_data = {x["timestamp"]: x["change"] for x in eth_data}
        eth_chart = [{"time": first_timestamp, "value": 0.0}]
        prev_change = 0
        for ts in range(first_timestamp + 300, last_timestamp, 300):
            change = 0
            if ts in eth_data:
                change = eth_data[ts]
            # Handle extreme outliers due to low liquidity data
            if abs(change) > 10:
                change = 0
            prev_change += change
            eth_chart.append({"time": ts, "value": prev_change})
    else:
        eth_chart = []

    # Add CORS headers to response
    response = make_response(
        jsonify(
            {
                "signals": signals_chart,
                "bitcoin": btc_chart,
                "ethereum": eth_chart,
            }
        )
    )
    response.headers.add("Access-Control-Allow-Origin", "https://pcapital.es")
    response.headers.add("Access-Control-Allow-Headers", "Content-Type")
    response.headers.add("Access-Control-Allow-Methods", "GET")
    return response


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    form = LoginForm()
    if form.validate_on_submit():
        user = db.session.scalar(
            sa.select(User).where(User.username == form.username.data)
        )

        # Check if user exists and password is correct
        if user is None or not user.check_password(form.password.data):
            app.logger.info(
                f"Attempted login with username {form.username.data} failed"
            )
            flash("Invalid username or password")
            return redirect(url_for("login"))

        # Check if 2FA is enabled for the user
        if user.otp_enabled:
            session["user_id"] = user.id
            session["remember_me"] = form.remember_me.data
            return redirect(url_for("verify_2fa"))

        # If 2FA is not enabled, log the user in directly
        login_user(user, remember=form.remember_me.data)
        app.logger.info(f"User {user.username} logged in")
        next_page = request.args.get("next")
        if not next_page or urlsplit(next_page).netloc != "":
            next_page = url_for("index")

        return redirect(next_page)

    return render_template("login.html", title="Sign In", form=form)


@app.route("/verify_2fa", methods=["GET", "POST"])
def verify_2fa():
    # Check if we have a user_id in the session
    if "user_id" not in session:
        return redirect(url_for("login"))

    user = db.session.get(User, session["user_id"])
    if user is None:
        session.pop("user_id", None)
        return redirect(url_for("login"))

    form = TwoFactorForm()
    if form.validate_on_submit():
        if user.verify_totp(form.token.data):
            login_user(user, remember=session.get("remember_me", False))

            # Clean up session
            session.pop("user_id", None)
            session.pop("remember_me", None)
            return redirect(url_for("index"))
        else:
            flash("Invalid 2FA token")

    return render_template("verify_2fa.html", title="Verify 2FA", form=form)


@app.route("/management_2fa", methods=["GET"])
@login_required
def management_2fa():
    return render_template(
        "management_2fa.html",
        title="2FA Management",
        otp_enabled=current_user.otp_enabled,
    )


@app.route("/setup_2fa", methods=["GET", "POST"])
@login_required
def setup_2fa():
    if current_user.otp_enabled:
        flash("2FA is already enabled for your account")
        return redirect(url_for("management_2fa"))

    # Generate a new OTP secret if not already set
    if not current_user.otp_secret:
        current_user.generate_otp_secret()
        db.session.commit()

    # Generate QR code
    totp_uri = current_user.get_totp_uri()
    img = qrcode.make(totp_uri)
    buffered = io.BytesIO()
    img.save(buffered)
    qr_code = base64.b64encode(buffered.getvalue()).decode("utf-8")

    # Validate the form
    form = TwoFactorSetupForm()
    if form.validate_on_submit():
        if current_user.verify_totp(form.token.data):
            current_user.otp_enabled = True
            db.session.commit()
            flash("2FA has been enabled successfully")
            return redirect(url_for("management_2fa"))
        else:
            flash("Invalid 2FA token")

    return render_template(
        "setup_2fa.html",
        title="Setup 2FA",
        form=form,
        qr_code=qr_code,
    )


@app.route("/disable_2fa", methods=["GET", "POST"])
@login_required
def disable_2fa():
    if not current_user.otp_enabled:
        flash("2FA is not enabled for your account")
        return redirect(url_for("management_2fa"))

    form = DisableTwoFactorForm()
    if form.validate_on_submit():
        if current_user.verify_totp(form.token.data):
            current_user.otp_enabled = False
            current_user.otp_secret = None
            db.session.commit()
            flash("2FA has been disabled successfully")
            return redirect(url_for("management_2fa"))
        else:
            flash("Invalid 2FA token")

    return render_template("disable_2fa.html", title="Disable 2FA", form=form)


@app.route("/logout")
def logout():
    logout_user()
    return redirect(url_for("login"))


@app.route("/manual")
@login_required
def manual():
    return render_template("manual.html", title="Manual")
