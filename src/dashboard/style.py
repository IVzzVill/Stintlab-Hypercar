"""Scoped Streamlit styling and a shared Plotly engineering theme."""
import plotly.graph_objects as go

BLUE = '#527BEE'
WHITE = '#E6EDF3'
MUTED = '#8B949E'
GRID = '#222B38'
AMBER = '#D9A441'

CSS = """
<style>
.stApp {background:#090C10;color:#E6EDF3;}
[data-testid="stSidebar"] {background:#121821;border-right:1px solid #222B38;}
[data-testid="stMainBlockContainer"] {padding-top:1.5rem;padding-bottom:2rem;max-width:1600px;}
[data-testid="stVerticalBlockBorderWrapper"] {background:#121821;border-color:#222B38;border-radius:4px;}
[data-testid="stMetric"] {min-height:64px;}
[data-testid="stMetricValue"], [data-testid="stMetricDelta"], [data-testid="stDataFrame"] {font-family:'JetBrains Mono',Consolas,monospace;font-variant-numeric:tabular-nums;}
[data-testid="stMetricValue"] {font-size:1.55rem;}
[data-testid="stMetricLabel"], [data-testid="stCaptionContainer"] {color:#8B949E;}
[data-testid="stTabs"] [role="tablist"] {gap:1.2rem;border-bottom:1px solid #222B38;}
[data-testid="stTabs"] [role="tab"] {padding:0.6rem 0.2rem;color:#8B949E;}
[data-testid="stTabs"] [aria-selected="true"] {color:#E6EDF3;}
[data-testid="stExpander"] {border:1px solid #222B38;border-radius:4px;}
[data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 {font-size:0.9rem;letter-spacing:.03em;}
@media (max-width: 1000px) {
  div[data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) {flex-wrap:wrap;}
  div[data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) > div[data-testid="stColumn"] {width:calc(50% - .5rem) !important;flex:1 1 calc(50% - .5rem) !important;min-width:0;}
}
.pitwall-eyebrow {font-family:Consolas,monospace;font-size:.7rem;letter-spacing:.14em;color:#8B949E;margin:0 0 .15rem;}
.pitwall-title {font-size:1.45rem;font-weight:650;letter-spacing:-.025em;margin:0;color:#E6EDF3;}
.pitwall-subtitle {font-size:.8rem;color:#8B949E;margin:.25rem 0 1rem;}
</style>
"""

def apply_plot_theme(fig):
    """Apply transparent canvas, subdued grid and high-contrast hover."""
    fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
        font={'family':'Inter, Arial, sans-serif', 'color':WHITE, 'size':12},
        colorway=[BLUE, WHITE, MUTED], margin={'l':45,'r':25,'t':50,'b':40},
        hoverlabel={'bgcolor':'#121821','bordercolor':'#526273','font_color':WHITE},
        legend={'orientation':'h','yanchor':'bottom','y':1.02,'xanchor':'right','x':1})
    fig.update_xaxes(showgrid=True, gridcolor=GRID, zeroline=False, linecolor=GRID, tickfont={'color':MUTED})
    fig.update_yaxes(showgrid=True, gridcolor=GRID, zeroline=False, linecolor=GRID, tickfont={'color':MUTED})
    return fig
