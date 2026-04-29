from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    IntegerField,
    PasswordField,
    RadioField,
    SelectField,
    StringField,
    SubmitField,
)
from wtforms.validators import DataRequired, InputRequired, Length, NumberRange


class LoginForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired()])
    password = PasswordField("Password", validators=[DataRequired()])
    remember_me = BooleanField("Remember Me")
    submit = SubmitField("Login")


class TwoFactorForm(FlaskForm):
    token = StringField(
        "Verification Code",
        validators=[DataRequired(), Length(min=6, max=6)],
    )
    submit = SubmitField("Verify")


class TwoFactorSetupForm(FlaskForm):
    token = StringField(
        "Verification Code",
        validators=[DataRequired(), Length(min=6, max=6)],
    )
    submit = SubmitField("Enable 2FA")


class DisableTwoFactorForm(FlaskForm):
    token = StringField(
        "Verification Code",
        validators=[DataRequired(), Length(min=6, max=6)],
    )
    submit = SubmitField("Disable 2FA")


class ChartConfigForm(FlaskForm):
    time_window = RadioField(
        "Alerts Performance Tracking Time Window",
        choices=[
            ("1H", "1 Hour"),
            ("2H", "2 Hours"),
            ("4H", "4 Hours"),
            ("8H", "8 Hours"),
        ],
        default="4H",
    )
    stop_loss = IntegerField(
        "Stop Loss %",
        validators=[
            InputRequired(),
            NumberRange(
                min=-100, max=0, message="Stop Loss % must be between -100 and 0"
            ),
        ],
    )

    submit = SubmitField("Update Chart Settings")


class ConfigForm(FlaskForm):
    min_swaps_for_pool_of_interest = IntegerField(
        "Minimum swaps in last hour",
        description="The minimum amount of swaps a token must have in the last hour. It should never be below 10",
        validators=[
            DataRequired(),
            NumberRange(min=10, message="Must be greater than or equal to 10"),
        ],
    )
    min_liquidity_in_usd = IntegerField(
        "Minimum Liquidity",
        description="The minimum liquidity the token's pool should have. Should not be lower than $5K",
        validators=[
            DataRequired(),
            NumberRange(min=5_000, message="Must be at least 5,000"),
        ],
    )
    min_mcap_in_usd = IntegerField(
        "Minimum Market Cap",
        description="The minimum market cap a token must have",
        validators=[DataRequired()],
    )
    max_mcap_in_usd = IntegerField(
        "Maximum Market Cap",
        description="The maximum market cap a token must have",
        validators=[DataRequired()],
    )
    max_tax = IntegerField(
        "Max Buy or Sell Tax",
        description="The max buy or sell tax a token can have",
        validators=[
            InputRequired(),
            NumberRange(min=0, max=100, message="Max tax must be between 0-100"),
        ],
    )
    max_non_locked_liquidity_percentage = IntegerField(
        "Max Non-locked Liquidity",
        description="The max percentage of the liquidity that is not locked or burnt that a token can have",
        validators=[
            InputRequired(),
            NumberRange(
                min=0,
                max=100,
                message="Max Non-Locked liquidity percentage must be between 0-100",
            ),
        ],
    )
    max_holding_percentage_top_5_holders = IntegerField(
        "Max Holding of Top 5 Holders",
        description="Max Percentage of Total Supply that the top 5 holders can have",
        validators=[
            InputRequired(),
            NumberRange(
                min=0,
                max=100,
                message="Max Holding percentage of top 5 holders must be between 0-100",
            ),
        ],
    )
    max_percentage_held_by_dev_wallet = IntegerField(
        "Max Holding of team wallets",
        description="Max percentage of Total Supply that the team wallets can hold",
        validators=[
            InputRequired(),
            NumberRange(
                min=0,
                max=100,
                message="Max holding percentage of team wallets must be between 0-100",
            ),
        ],
    )
    min_holder_count = IntegerField(
        "Minimum amount of holders",
        description="Minimum amount of holders a token must have",
        validators=[
            DataRequired(),
            NumberRange(min=1, message="Minimum amount of holder must be at least 1"),
        ],
    )
    min_days_since_token_creation = IntegerField(
        "Minimum amount of days since token created",
        description="Minimum amount of days a token must have been created for",
        validators=[
            InputRequired(),
            NumberRange(
                min=0,
                message="Minimum amount of days since token creation must be at least 0",
            ),
        ],
    )
    min_days_since_trading_started = IntegerField(
        "Minimum amount of days a token has been traded for",
        description="Minimum amount of days a token must have been tradeable for",
        validators=[
            InputRequired(),
            NumberRange(
                min=0,
                message="Minimum amount of days a token has been traded for must be at least 0",
            ),
        ],
    )
    min_24h_usd_volume_as_percentage_of_mcap = IntegerField(
        "Minimum 24H Volume as a percentage of Market Cap",
        description="Minimum 24H Volume a token must have as a percentage of it's Market Cap. (If a token has 100M Mcap and this value is set to 25 this means the token must have at least 25M 24H volume)",
        validators=[
            InputRequired(),
            NumberRange(
                min=0,
                message="Minimum 24H USD volume as a percentage of Market Cap must be at least 0",
            ),
        ],
    )
    active_addresses_hours = IntegerField(
        "Active Addresses Time Window Hours",
        description="Active addresses time window hours. If prices are rising, but the number of AA has stayed relatively flat -> prices are maniuplated by whales. These rallies are not sustainable and price reversal is imminent. This could be a trap to draw in exit liquidity. Conversely: If price is falling, but AA is rising, then its a bullish signal.",
        validators=[
            DataRequired(),
            NumberRange(
                min=1,
                max=84,
                message="Active Addresses Hours must be between 1 and 84",
            ),
        ],
    )
    std_multiple_for_outlier = IntegerField(
        "Standard Deviation Multiple for Outlier",
        description="The multiplier for the standard deviation of 1H buys that a single buy must pass in order to send alert",
        validators=[
            InputRequired(),
            NumberRange(
                min=0,
                message="Standard Deviation Multiple for Outlier must be at least 0",
            ),
        ],
    )
    top_holder_min_sell_percentage_of_balance = IntegerField(
        "Top Holder Min Balance Sell Percentage",
        description="Minimum percentage of balance a top holder must sell in order to send top holder sell alert",
        validators=[
            DataRequired(),
            NumberRange(
                min=1,
                message="Minimum Percentage a Top Holder must sell to get alert should be at least 1",
            ),
        ],
    )
    volume_spike_multiplier = IntegerField(
        "Volume Spike Multiplier",
        description="Multiplier that volume must be above average volume over the last 2 Hours in order to send volume spike alert",
        validators=[
            DataRequired(),
            NumberRange(min=1, message="Volume Spike Multiplier should be at least 1"),
        ],
    )
    volume_spike_min_price_change_percentage = IntegerField(
        "Volume Spike Min Price Change Percentage",
        description="Minimum price change percentage required for volume spike alerts (e.g., 5 for 5% price increase)",
        validators=[
            InputRequired(),
            NumberRange(
                min=0,
                message="Volume Spike Min Price Change Percentage should be at least 0",
            ),
        ],
    )
    ignore_token_time_value = IntegerField(
        "Ignore Token Time Value",
        description="How long to ignore a token after a signal is generated",
        validators=[
            DataRequired(),
            NumberRange(min=1, message="Ignore token time value must be at least 1"),
        ],
    )
    ignore_token_time_multiplier = SelectField(
        "Ignore Token Time Unit",
        description="Time unit for the ignore token duration",
        choices=[
            ("minutes", "Mins"),
            ("hours", "Hours"),
            ("days", "Days"),
        ],
        default="hours",
    )
    submit = SubmitField("Update Values")

    # NOTE: This is for display purposes
    field_to_units = {
        "min_swaps_for_pool_of_interest": "count",
        "min_liquidity_in_usd": "USD",
        "min_mcap_in_usd": "USD",
        "max_mcap_in_usd": "USD",
        "max_tax": "%",
        "max_non_locked_liquidity_percentage": "%",
        "max_holding_percentage_top_5_holders": "%",
        "max_percentage_held_by_dev_wallet": "%",
        "min_holder_count": "count",
        "min_days_since_token_creation": "count",
        "min_days_since_trading_started": "count",
        "min_24h_usd_volume_as_percentage_of_mcap": "%",
        "active_addresses_hours": "number",
        "std_multiple_for_outlier": "number",
        "top_holder_min_sell_percentage_of_balance": "%",
        "volume_spike_multiplier": "number",
        "volume_spike_min_price_change_percentage": "%",
    }


class SolanaConfigForm(FlaskForm):
    min_liquidity_in_usd = IntegerField(
        "Minimum Liquidity",
        description="The minimum liquidity the token's pool should have. Should not be lower than $5K",
        validators=[
            DataRequired(),
            NumberRange(min=5_000, message="Must be at least 5,000"),
        ],
    )
    min_mcap_in_usd = IntegerField(
        "Minimum Market Cap",
        description="The minimum market cap a token must have",
        validators=[DataRequired()],
    )
    max_mcap_in_usd = IntegerField(
        "Maximum Market Cap",
        description="The maximum market cap a token must have",
        validators=[DataRequired()],
    )
    max_holding_percentage_top_5_holders = IntegerField(
        "Max Holding of Top 5 Holders",
        description="Max Percentage of Total Supply that the top 5 holders can have",
        validators=[
            InputRequired(),
            NumberRange(
                min=0,
                max=100,
                message="Max Holding percentage of top 5 holders must be between 0-100",
            ),
        ],
    )
    min_holder_count = IntegerField(
        "Minimum amount of holders",
        description="Minimum amount of holders a token must have",
        validators=[
            DataRequired(),
            NumberRange(min=1, message="Minimum amount of holder must be at least 1"),
        ],
    )
    min_24h_usd_volume_as_percentage_of_mcap = IntegerField(
        "Minimum 24H Volume as a percentage of Market Cap",
        description="Minimum 24H Volume a token must have as a percentage of it's Market Cap. (If a token has 100M Mcap and this value is set to 25 this means the token must have at least 25M 24H volume)",
        validators=[
            InputRequired(),
            NumberRange(
                min=0,
                message="Minimum 24H USD volume as a percentage of Market Cap must be at least 0",
            ),
        ],
    )
    std_multiple_for_outlier = IntegerField(
        "Standard Deviation Multiple for Outlier",
        description="The multiplier for the standard deviation of 1H buys that a single buy must pass in order to send alert",
        validators=[
            InputRequired(),
            NumberRange(
                min=0,
                message="Standard Deviation Multiple for Outlier must be at least 0",
            ),
        ],
    )
    top_holder_min_sell_percentage_of_balance = IntegerField(
        "Top Holder Min Balance Sell Percentage",
        description="Minimum percentage of balance a top holder must sell in order to send top holder sell alert",
        validators=[
            DataRequired(),
            NumberRange(
                min=1,
                message="Minimum Percentage a Top Holder must sell to get alert should be at least 1",
            ),
        ],
    )
    volume_spike_multiplier = IntegerField(
        "Volume Spike Multiplier",
        description="Multiplier that volume must be above average volume over the last 6 Hours in order to send volume spike alert",
        validators=[
            DataRequired(),
            NumberRange(min=1, message="Volume Spike Multiplier should be at least 1"),
        ],
    )
    volume_spike_min_price_change_percentage = IntegerField(
        "Volume Spike Min Price Change Percentage",
        description="Minimum price change percentage required for volume spike alerts (e.g., 5 for 5% price increase)",
        validators=[
            InputRequired(),
            NumberRange(
                min=0,
                message="Volume Spike Min Price Change Percentage should be at least 0",
            ),
        ],
    )
    ignore_token_time_value = IntegerField(
        "Ignore Token Time Value",
        description="How long to ignore a token after a signal is generated",
        validators=[
            DataRequired(),
            NumberRange(min=1, message="Ignore token time value must be at least 1"),
        ],
    )
    ignore_token_time_multiplier = SelectField(
        "Ignore Token Time Unit",
        description="Time unit for the ignore token duration",
        choices=[
            ("minutes", "Mins"),
            ("hours", "Hours"),
            ("days", "Days"),
        ],
        default="hours",
    )
    submit = SubmitField("Update Values")

    # NOTE: This is for display purposes
    field_to_units = {
        "min_liquidity_in_usd": "USD",
        "min_mcap_in_usd": "USD",
        "max_mcap_in_usd": "USD",
        "max_holding_percentage_top_5_holders": "%",
        "min_holder_count": "count",
        "min_24h_usd_volume_as_percentage_of_mcap": "%",
        "std_multiple_for_outlier": "number",
        "top_holder_min_sell_percentage_of_balance": "%",
        "volume_spike_multiplier": "number",
        "volume_spike_min_price_change_percentage": "%",
    }
