import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
from plotly.subplots import make_subplots


HEIGHT = 800
WIDTH = 1200
GRID_COLOR = "gray"
BACKGROUND_COLOR = "black"
FONT_COLOR = "white"
HOLDERS_IN_PROFIT_FONT_COLOR = "rgb(253, 187, 47)"
TITLE_FONT_SIZE = 32
AXIS_TITLE_FONT_SIZE = 28
TICK_FONT_SIZE = 26


def create_candlestick_chart(
    chart_title: str,
    save_to_path: str,
    candlestick_data: list[dict],
    holders_in_profit_snapshots: list[dict] = [],
) -> None:
    candles = pd.DataFrame(candlestick_data)
    candles["timestamp"] = pd.to_datetime(candles["timestamp"], unit="s")
    candles = candles.set_index("timestamp")

    # Create a subplot with 2 rows and 1 column, with secondary y-axis for first row
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.05,
        row_heights=[0.7, 0.3],  # Allocate 70% to candlesticks, 30% to volume
        specs=[[{"secondary_y": True}], [{"secondary_y": False}]],
    )

    # Add holders in profit percentage line first (so it's behind candlesticks) if data is provided
    if holders_in_profit_snapshots:
        # Convert timestamps to datetime objects for proper plotting
        timestamps = [
            pd.to_datetime(snapshot["timestamp"], unit="s")
            for snapshot in holders_in_profit_snapshots
        ]
        percentages = [
            snapshot["holders_in_profit_percentage"]
            for snapshot in holders_in_profit_snapshots
        ]

        fig.add_trace(
            go.Scatter(
                x=timestamps,
                y=percentages,
                mode="lines",
                name="% of Holders in Profit",
                line=dict(color="rgba(253, 187, 47, 0.75)", width=3),
                marker=dict(size=6),
                showlegend=True,
            ),
            row=1,
            col=1,
            secondary_y=True,
        )

    # Add candlestick chart to the first row
    fig.add_trace(
        go.Candlestick(
            x=candles.index,
            open=candles["open"],
            high=candles["high"],
            low=candles["low"],
            close=candles["close"],
            name="Price",
            showlegend=True,
        ),
        row=1,
        col=1,
    )

    # Create volume bars with colors based on price movement
    volume_colors = [
        "rgba(44, 160, 44, 0.9)" if close > open_ else "rgba(214, 39, 40, 0.9)"
        for open_, close in zip(candles["open"], candles["close"])
    ]

    # Add volume bars to the second row
    fig.add_trace(
        go.Bar(
            x=candles.index,
            y=candles["volume"],
            showlegend=False,
            marker={
                "color": volume_colors,
            },
        ),
        row=2,
        col=1,
    )

    # Update layout
    fig.update_layout(
        title={
            "text": chart_title,
            "x": 0.5,
            "xanchor": "center",
            "yanchor": "top",
            "font": {"size": TITLE_FONT_SIZE},
        },
        height=HEIGHT,
        width=WIDTH,
        plot_bgcolor=BACKGROUND_COLOR,
        paper_bgcolor=BACKGROUND_COLOR,
        font={"color": FONT_COLOR},
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=0.99,
            xanchor="center",
            x=0.5,
            font=dict(size=16),
            bgcolor="rgba(0,0,0,0.5)",
        ),
    )

    # Turn off rangeslider
    fig.update_xaxes(rangeslider_visible=False)

    # Update primary y-axis for candlestick chart (price, right side)
    fig.update_yaxes(
        title="Price $",
        row=1,
        col=1,
        showgrid=True,
        gridcolor=GRID_COLOR,
        tickformat=".2g",
        title_font={"size": AXIS_TITLE_FONT_SIZE},
        tickfont={"size": TICK_FONT_SIZE},
        side="right",  # Place price axis on right side
        title_standoff=15,  # Add some padding between axis and title
        range=[candles["low"].min(), candles["high"].max()],
        secondary_y=False,
    )

    # Update secondary y-axis for holders in profit percentage (left side)
    fig.update_yaxes(
        title="% of Holders in Profit",
        row=1,
        col=1,
        showgrid=False,  # No grid for secondary axis to avoid clutter
        zeroline=False,  # Remove the zero line
        tickformat=".1f",
        title_font={
            "size": AXIS_TITLE_FONT_SIZE,
            "color": HOLDERS_IN_PROFIT_FONT_COLOR,
        },
        tickfont={
            "size": TICK_FONT_SIZE,
            "color": HOLDERS_IN_PROFIT_FONT_COLOR,
        },
        side="left",  # Place percentage axis on left side
        title_standoff=15,
        range=[0, 100],  # Range from 0% to 100%
        ticksuffix="%",  # Add % suffix to tick labels
        secondary_y=True,
    )

    # Update y-axis for volume bars (bottom subplot)
    fig.update_yaxes(
        title="Volume $",
        row=2,
        col=1,
        showgrid=True,
        gridcolor=GRID_COLOR,
        title_font={"size": AXIS_TITLE_FONT_SIZE},
        tickfont={"size": TICK_FONT_SIZE},
        side="right",  # Place y-axis title on right side
        title_standoff=15,  # Add some padding between axis and title
    )

    # Update common x-axis properties
    fig.update_xaxes(
        title_font={"size": AXIS_TITLE_FONT_SIZE},
        tickfont={"size": TICK_FONT_SIZE},
        gridcolor=GRID_COLOR,
    )

    pio.write_image(fig, save_to_path, format="png", width=WIDTH, height=HEIGHT)
