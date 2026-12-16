"""Warm, soft look: cream page, terracotta actions, rounded fields and panels.

Colours live in CSS variables (--cf-*) so pages, Quasar and AG Grid share one palette.
"""

from __future__ import annotations

from nicegui import app, ui

PALETTE = {
    "page": "#FBF7F2",  # cream
    "surface": "#FFFFFF",
    "sunken": "#F5EEE6",  # warm sand: table header, log, icon wells
    "border": "#EADFD3",
    "border_strong": "#D9C3AF",
    "text": "#2B2118",  # espresso
    "muted": "#6E5F53",
    "primary": "#B8532D",  # terracotta, 4.9:1 on white
    "primary_soft": "#FCE9DE",
    "primary_ink": "#9A4423",  # terracotta text on primary_soft
    "sage": "#5F8467",
    "sage_soft": "#E7F0E8",
    "honey": "#85570F",
    "honey_soft": "#FBF0DA",
    "brick": "#A63D2A",
    "brick_soft": "#F8E3DE",
}

_ROOT = ":root { " + " ".join(f"--cf-{k.replace('_', '-')}: {v};" for k, v in PALETTE.items()) + " }"

_CSS = (
    _ROOT
    + """
:root {
  --cf-radius: 14px; --cf-radius-lg: 20px;
  --cf-shadow: 0 1px 2px rgba(43,33,24,.04), 0 10px 28px -16px rgba(43,33,24,.18);
}
body, .q-page, .q-layout { background: var(--cf-page) !important; color: var(--cf-text); }
/* One type scale for the whole app: 15px text, 13px labels and hints, 12px floated labels */
:root { --cf-font: ui-sans-serif, system-ui, -apple-system, "SF Pro Text", "Segoe UI", Roboto, sans-serif;
        --cf-text-size: 15px; --cf-small-size: 13px; --cf-field-h: 56px; }
body, .q-field, .q-btn, .q-item, .q-chip, .q-menu, .q-notification, .q-tooltip, input, textarea, button {
  font-family: var(--cf-font) !important; }
body { font-size: var(--cf-text-size); -webkit-font-smoothing: antialiased; }
.nicegui-content { max-width: 1240px; margin: 0 auto; padding: 28px 24px 120px; gap: 20px; }

/* Header */
.cf-header { background: rgba(251,247,242,.92) !important; backdrop-filter: blur(8px);
             border-bottom: 1px solid var(--cf-border); color: var(--cf-text) !important;
             padding: 10px 24px !important; box-shadow: none !important; }
.cf-logo { width: 34px; height: 34px; border-radius: 11px; background: var(--cf-primary); color: #fff;
           display: grid; place-items: center; }
.cf-brand { font-weight: 700; font-size: 17px; letter-spacing: -.01em; }
.cf-nav a { color: var(--cf-muted); text-decoration: none; padding: 7px 14px; border-radius: 999px;
            font-weight: 500; white-space: nowrap; transition: background .15s, color .15s; }
.cf-nav a:hover { background: var(--cf-sunken); color: var(--cf-text); }
.cf-nav a.active { background: var(--cf-primary-soft); color: var(--cf-primary-ink); }
.cf-lang { background: var(--cf-sunken); border-radius: 999px; padding: 2px; flex-shrink: 0; }
.cf-lang .q-btn { color: var(--cf-muted); border-radius: 999px; padding: 3px 10px; min-height: 28px;
                  font-size: 12px; font-weight: 600; }
.cf-lang .q-btn.active { background: var(--cf-surface); color: var(--cf-primary-ink); }
.cf-running { color: var(--cf-primary-ink) !important; background: var(--cf-primary-soft);
              padding: 6px 12px; border-radius: 999px; font-weight: 600; text-decoration: none; }

/* Type */
.cf-title { font-size: 28px; font-weight: 700; letter-spacing: -.015em; line-height: 1.2; }
.cf-subtitle { color: var(--cf-muted); font-size: 15px; }
.cf-h { font-size: 16px; font-weight: 650; }
.cf-hint { color: var(--cf-muted); font-size: 13px; line-height: 1.45; }
.cf-step { width: 24px; height: 24px; border-radius: 999px; background: var(--cf-primary); color: #fff;
           display: inline-grid; place-items: center; font-size: 13px; font-weight: 700; flex: none; }

/* Panels: one level, never nested */
.cf-panel { background: var(--cf-surface); border: 1px solid var(--cf-border);
            border-radius: var(--cf-radius-lg); padding: 22px; box-shadow: var(--cf-shadow); }

/* Mode tiles */
.cf-modes { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; width: 100%; }
.cf-mode { cursor: pointer; border: 1.5px solid var(--cf-border); border-radius: var(--cf-radius-lg);
           background: var(--cf-surface); padding: 16px 18px; display: flex; gap: 14px; align-items: flex-start;
           transition: border-color .15s, background .15s, transform .15s; }
.cf-mode:hover { border-color: var(--cf-border-strong); transform: translateY(-1px); }
.cf-mode.selected { border-color: var(--cf-primary); background: var(--cf-primary-soft); }
.cf-mode-icon { width: 40px; height: 40px; border-radius: 12px; display: grid; place-items: center; flex: none;
                background: var(--cf-sunken); color: var(--cf-primary); }
.cf-mode.selected .cf-mode-icon { background: var(--cf-primary); color: #fff; }
.cf-mode-name { font-weight: 650; font-size: 15px; }
.cf-mode-desc { color: var(--cf-muted); font-size: 13px; line-height: 1.4; margin-top: 2px; }

/* Fields: soft and rounded */
.q-field--outlined .q-field__control { border-radius: var(--cf-radius) !important; background: var(--cf-surface); }
.q-field--outlined .q-field__control:before { border-color: var(--cf-border) !important; }
.q-field--outlined:hover .q-field__control:before { border-color: var(--cf-border-strong) !important; }
.q-field--outlined.q-field--focused .q-field__control:after { border-color: var(--cf-primary) !important;
                                                             border-width: 1.5px !important; }
.q-field__label { color: var(--cf-muted); }
.q-field__native, .q-field__input { color: var(--cf-text); }
.q-chip { border-radius: 999px !important; background: var(--cf-primary-soft) !important;
          color: var(--cf-text) !important; font-weight: 500; }
.q-chip .q-chip__icon--remove { color: var(--cf-muted); opacity: .8; }
.q-chip--outline { background: var(--cf-surface) !important; border-color: var(--cf-border-strong) !important; }
.q-menu { border-radius: var(--cf-radius) !important; box-shadow: 0 14px 36px -10px rgba(43,33,24,.28) !important; }
.q-item--active, .q-manual-focusable--focused { color: var(--cf-primary) !important; }

/* Buttons: pills */
.q-btn { border-radius: 999px !important; text-transform: none !important; font-weight: 600; letter-spacing: 0; }
.q-btn--outline:before { border-color: var(--cf-border-strong) !important; }
.cf-btn-main { padding: 8px 24px !important; font-size: 15px;
               box-shadow: 0 8px 18px -10px rgba(184,83,45,.8) !important; }

.q-checkbox__bg { border-radius: 6px !important; }

/* Status pills */
.cf-pill { display: inline-flex; align-items: center; gap: 6px; padding: 3px 11px; border-radius: 999px;
           font-size: 13px; font-weight: 600; white-space: nowrap; line-height: 1.5; }
.cf-pill::before { content: ""; width: 7px; height: 7px; border-radius: 50%; background: currentColor; }
.cf-pill.done { background: var(--cf-sage-soft); color: #42624A; }
.cf-pill.running { background: var(--cf-primary-soft); color: var(--cf-primary-ink); }
.cf-pill.stopped, .cf-pill.paused, .cf-pill.waiting, .cf-pill.demo { background: var(--cf-honey-soft); color: var(--cf-honey); }
.cf-pill.blocked, .cf-pill.error { background: var(--cf-brick-soft); color: var(--cf-brick); }
.cf-pill.new { background: var(--cf-sunken); color: var(--cf-muted); }
.cf-pill.demo::before { display: none; }

/* Notices */
.cf-notice { border-radius: var(--cf-radius); padding: 12px 16px; display: flex; gap: 10px;
             align-items: flex-start; width: 100%; line-height: 1.45; }
.cf-notice.bad { background: var(--cf-brick-soft); color: var(--cf-brick); }
.cf-notice.warn { background: var(--cf-honey-soft); color: var(--cf-honey); }
.cf-notice.ok { background: var(--cf-sage-soft); color: #42624A; }
.cf-notice.info { background: var(--cf-sunken); color: var(--cf-text); }

/* Stats */
.cf-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; width: 100%; }
.cf-stat { background: var(--cf-sunken); border-radius: var(--cf-radius); padding: 12px 16px; }
.cf-stat .v { font-size: 22px; font-weight: 700; font-variant-numeric: tabular-nums; }
.cf-stat .k { color: var(--cf-muted); font-size: 13px; }

/* Progress */
.q-linear-progress { border-radius: 999px; overflow: hidden; height: 10px !important;
                     background: var(--cf-sunken) !important; color: var(--cf-primary) !important; }
.q-linear-progress__track { opacity: 0 !important; }
.q-linear-progress__model { border-radius: 999px; }

/* Log */
.cf-log { background: var(--cf-sunken) !important; border: none !important; border-radius: var(--cf-radius);
          font-size: 12px; color: var(--cf-text); padding: 10px 14px; }

/* Sticky action bar */
.cf-actionbar { position: fixed; left: 0; right: 0; bottom: 0; z-index: 10; padding: 14px 24px;
                background: rgba(251,247,242,.94); backdrop-filter: blur(8px); border-top: 1px solid var(--cf-border); }
.cf-actionbar-inner { max-width: 1192px; margin: 0 auto; display: flex; align-items: center; gap: 16px;
                      flex-wrap: wrap; }

/* History rows */
.cf-row { background: var(--cf-surface); border: 1px solid var(--cf-border); border-radius: var(--cf-radius-lg);
          padding: 14px 18px; width: 100%; transition: border-color .15s, box-shadow .15s; }
.cf-row:hover { border-color: var(--cf-border-strong); box-shadow: var(--cf-shadow); }
.cf-row a.cf-row-title { color: var(--cf-text); text-decoration: none; font-weight: 650; font-size: 16px; }
.cf-row a.cf-row-title:hover { color: var(--cf-primary); }

/* AG Grid in warm colours */
.cf-grid { border-radius: var(--cf-radius-lg); overflow: hidden; border: 1px solid var(--cf-border);
  box-shadow: var(--cf-shadow);
  --ag-font-family: inherit; --ag-font-size: 13px; --ag-foreground-color: var(--cf-text);
  --ag-data-color: var(--cf-text); --ag-secondary-foreground-color: var(--cf-muted);
  --ag-background-color: var(--cf-surface); --ag-header-background-color: var(--cf-sunken);
  --ag-header-foreground-color: var(--cf-muted); --ag-border-color: var(--cf-border);
  --ag-row-border-color: #F1E8DE; --ag-row-hover-color: #FDF5EF; --ag-odd-row-background-color: #FFFDFB;
  --ag-selected-row-background-color: var(--cf-primary-soft); --ag-range-selection-border-color: var(--cf-primary);
  --ag-alpine-active-color: var(--cf-primary); --ag-balham-active-color: var(--cf-primary);
  --ag-checkbox-checked-color: var(--cf-primary); --ag-input-focus-border-color: var(--cf-primary);
  --ag-wrapper-border-radius: 0; --ag-borders: none; }
.cf-grid .ag-root-wrapper { border: none !important; }
.cf-grid a { color: var(--cf-primary); font-weight: 600; text-decoration: none; }
.cf-grid a:hover { text-decoration: underline; }

/* Expansion (filters) */
.cf-expansion .q-expansion-item__container > .q-item { border-radius: var(--cf-radius-lg); padding: 14px 18px; }
.cf-expansion .q-expansion-item__content { padding: 0 18px 18px; }
.cf-expansion .nicegui-expansion-content { padding: 0 !important; }

.cf-panel.cf-expansion { padding: 0; }
.cf-expansion .q-item__label--caption { color: var(--cf-primary-ink); }

/* Code block */
.nicegui-code { border-radius: var(--cf-radius) !important; border: none !important; background: var(--cf-sunken) !important; }

/* Fields: same height, text size and placeholder style everywhere */
.q-field__control, .q-field__marginal { min-height: var(--cf-field-h) !important; }
.q-field:not(.q-field--auto-height) .q-field__control { height: var(--cf-field-h) !important; }
.q-field__native, .q-field__input, .q-field__prefix, .q-field__suffix, .q-select__dropdown-icon,
.q-field__native span, .q-item__label { font-size: var(--cf-text-size) !important; color: var(--cf-text); }
.q-field__label { font-size: var(--cf-text-size) !important; color: var(--cf-muted) !important; font-weight: 400; }
.q-field--float .q-field__label { transform: translateY(-40%) scale(.8) !important; font-weight: 500; }
.q-field__native::placeholder, .q-field__input::placeholder { font-size: var(--cf-text-size);
  color: var(--cf-muted); opacity: 1; font-weight: 400; }
.q-field__bottom { font-size: var(--cf-small-size) !important; color: var(--cf-muted) !important;
                   padding: 6px 14px 0 !important; min-height: 0; }
.q-field__prepend .q-icon, .q-field__append .q-icon { font-size: 20px; color: var(--cf-muted); }
.q-field .q-chip { font-size: 14px; height: 28px; margin: 3px 4px 3px 0; }
.q-checkbox__label, .q-toggle__label { font-size: var(--cf-text-size); }
.cf-field-s { width: 168px; }
.cf-field-m { width: 248px; }

.cf-chosen .q-chip { background: var(--cf-primary-soft) !important; color: var(--cf-primary-ink) !important;
                    font-weight: 600; margin: 0; }
.cf-chosen .q-chip .q-chip__icon--remove { color: var(--cf-primary-ink); }

.q-field__native .q-chip ~ input::placeholder { color: transparent; }

/* Notifications */
.q-notification { border-radius: var(--cf-radius) !important; }

/* Focus for keyboard users */
a:focus-visible, .cf-mode:focus-visible, .q-btn:focus-visible { outline: 2px solid var(--cf-primary);
                                                               outline-offset: 2px; }
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
@media (max-width: 760px) {
  .nicegui-content { padding: 18px 14px 150px; }
  .cf-title { font-size: 23px; }
  .cf-modes { grid-template-columns: 1fr; }
  .cf-nav a { padding: 6px 8px; font-size: 14px; }
  .cf-header, .cf-header > a { gap: 8px !important; }
  .cf-nav { gap: 0 !important; }
  .cf-header .cf-running { display: none !important; }
  .cf-header .cf-pill.demo { display: none; }
  .cf-lang .q-btn { padding: 3px 7px; }
  .cf-header { padding: 8px 12px !important; }
  .cf-field-s, .cf-field-m { width: calc(50% - 8px); }
}
"""
)


def apply_theme() -> None:
    """Run once before ui.run: Quasar brand colours, shared CSS, rounded outlined fields."""
    app.colors(
        primary=PALETTE["primary"],
        secondary=PALETTE["sage"],
        accent=PALETTE["honey"],
        positive=PALETTE["sage"],
        negative=PALETTE["brick"],
        warning=PALETTE["honey"],
        info=PALETTE["muted"],
    )
    ui.add_css(_CSS, shared=True)
    for element in (ui.input, ui.number, ui.select, ui.input_chips):
        element.default_props("outlined stack-label")
    ui.button.default_props("unelevated no-caps")
