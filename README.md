# KarolyA-dex-scanner
An onchain dex scanner that generates signals based on trade metrics and filters


## Running
### App (Locally)
```bash
flask run --debug
```

### Scanner
```bash
python run_scanner.py
```

### Monitor
```bash
python run_monitor.py
```


## Filter/Signal Logic
1. We scan all the actively traded pools for the last 1 hour
2. We make sure the pool meets the `MIN_LIQUIDITY_IN_USD` 
3. We make sure the token's market cap is within the `MARKET_CAP_RANGE_IN_USD`
4. We make sure the token was created at least `MIN_DAYS_SINCE_TOKEN_CREATION` days ago
5. We make sure the token has been traded for at least `MIN_DAYS_SINCE_TRADING_STARTED` days
6. We optain a token report from honeypot.is and make sure that:
    1. Token contract is open source / verified
    2. Token is not flagged as a honeypot (This checks blacklist)
    3. Buy Tax and Sell Tax are not above `MAX_BUY_OR_SELL_TAX`
7. We obtain a token report from gopluslabs.io and make sure that:
    1. Token is not flagged as a honeypot (This checks blacklist)
    2. Token contract ownership is renounced
    3. Make sure token is not mintable
    4. Holder count is at least `MIN_HOLDER_COUNT`
    5. Non-locked liquidity is below the percentage threshold `MAX_NON_LOCKED_LIQUIDITY_PERCENTAGE`
    6. Top 5 holders (wallets) hold less than the `MAX_HOLDING_PERCENTAGE_TOP_5_HOLDERS` percentage of total supply
    7. Dev wallet dosen't hold more than `MAX_PERCENTAGE_OF_TOTAL_SUPPLY_HELD_BY_DEV_WALLET` percentage of total supply
8. We make sure 24H USD Volume is above the `MIN_24H_USD_VOLUME_AS_PERCENTAGE_OF_MARKET_CAP`
9. We make sure that the **1 Hour** buy transaction amount **outlier** is above the **1 Hour** buy amount standard deviation (without outlier) times `STD_MULTIPLE_FOR_OUTLIER` (all of this using data for the **last hour**)
10. We gather and prepare all data and metrics required for our alert message.
11. We send the alert message.

**Note:** All `CAPS` values on the logic steps are configurable parameters


## API Dependencies
The scanner depends on a few external APIs
- Telegram: For alert sending
- Node provider: For onchain reading and scanning
- Defillama: For latest USD price of ETH
- Etherscan: For contract creation data
- GoPlus: For security report
- Honeypot.is: For security report

Out all of these APIs we require (free) api keys for the following:


### Telegram
Message `/newbot` to @BotFather on telegram and follow the prompts. You will be given a "bot token"


### Node Provider
Alchemy is the recommended nope provider. It's free plan will cover everything required for the scanner to work.  
Head over to https://www.alchemy.com/ create a free account and obtain the free api key


### Etherscan API key
Head over to https://etherscan.io/ create a free account and obtain free api key 


## DB Management
### Adding a new user
```bash
flask shell
>>> u = User(username='susan')
>>> u.set_password('cat')
>>> db.session.add(u)
>>> db.session.commit()
>>> exit()
```

### Database Migrations
To generate a new migration, run the following command:
```bash
flask db migrate -m "migration message"
```
To upgrade db
```bash
flask db upgrade
```
To downgrade db
```bash
flask db downgrade
```

