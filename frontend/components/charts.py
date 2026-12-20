"""Plotly chart builders for the Agent and Admin analytics dashboards."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

PALETTE = ["#2563eb", "#0ea5e9", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6"]


def _style_figure(fig):
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=20, r=20, t=48, b=24),
        height=320,
        font=dict(size=12),
    )
    return fig


def bar_chart_from_dict(data: dict[str, int], title: str, x_label: str, y_label: str = "Count"):
    if not data:
        return None
    df = pd.DataFrame({"label": list(data.keys()), "count": list(data.values())})
    fig = px.bar(
        df,
        x="label",
        y="count",
        title=title,
        labels={"label": x_label, "count": y_label},
        color="label",
        color_discrete_sequence=PALETTE,
    )
    fig.update_layout(showlegend=False)
    return _style_figure(fig)


def pie_chart_from_dict(data: dict[str, int], title: str):
    if not data:
        return None
    df = pd.DataFrame({"label": list(data.keys()), "count": list(data.values())})
    fig = px.pie(
        df,
        names="label",
        values="count",
        title=title,
        hole=0.45,
        color_discrete_sequence=PALETTE,
    )
    return _style_figure(fig)


def daily_trend_chart(daily_conversations: list[dict]):
    if not daily_conversations:
        return None
    df = pd.DataFrame(daily_conversations)
    fig = px.area(
        df,
        x="date",
        y="count",
        markers=True,
        title="Daily Conversation Trends",
        color_discrete_sequence=["#2563eb"],
    )
    return _style_figure(fig)


def ai_vs_human_chart(ai_resolved: int, human_resolved: int):
    fig = go.Figure(
        data=[
            go.Bar(
                x=["AI Resolved", "Human Resolved"],
                y=[ai_resolved, human_resolved],
                marker_color=["#2563eb", "#10b981"],
                text=[ai_resolved, human_resolved],
                textposition="auto",
            )
        ]
    )
    fig.update_layout(title="AI vs. Human Resolution")
    return _style_figure(fig)


def agent_performance_chart(agent_performance: list[dict]):
    if not agent_performance:
        return None
    df = pd.DataFrame(agent_performance)
    fig = go.Figure(
        data=[
            go.Bar(name="Assigned", x=df["agent_name"], y=df["assigned_tickets"], marker_color="#0ea5e9"),
            go.Bar(name="Resolved", x=df["agent_name"], y=df["resolved_tickets"], marker_color="#10b981"),
        ]
    )
    fig.update_layout(barmode="group", title="Agent Performance")
    return _style_figure(fig)
