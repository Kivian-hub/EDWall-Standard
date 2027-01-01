"""Offline preferences for single-use local windows. Never persist form values."""
from base64 import b64encode
from hashlib import sha256
from html import escape


def words(en, ru):
    return f'<span lang="en">{escape(en)}</span><span lang="ru">{escape(ru)}</span>'


_STYLE = """
*{box-sizing:border-box}
:root{color-scheme:light;--paper:#f0f4fa;--card:#fff;--ink:#16243b;--line:#bbc6d3;--accent:LIGHT;--on:#fff;--gap:1rem}
:root[data-tone=dark]{color-scheme:dark;--paper:#101824;--card:#192738;--ink:#eef5ff;--line:#566881;--accent:DARK;--on:#0d1925}
:root[data-interface=eims]{--paper:var(--card);--radius:0;font-family:Arial,sans-serif}
:root[data-interface=studio]{--radius:12px}
:root[data-density=compact]{--gap:.5rem}
html[lang=en] [lang=ru],html[lang=ru] [lang=en],[hidden]{display:none!important}
body{background:var(--paper);color:var(--ink);margin:0;font:16px/1.5 system-ui,sans-serif;overflow-wrap:anywhere}
header{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem;padding:.75rem 4vw;border-bottom:1px solid var(--line);background:var(--card)}
header strong{margin-right:auto;color:var(--accent)}header label{display:grid;font-size:.82rem}
main{margin:3vh auto;max-width:min(56rem,94%);padding:clamp(.8rem,3vw,2rem);border:1px solid var(--line);border-radius:var(--radius,4px);background:var(--card)}
[data-interface=studio] main{border-top:4px solid var(--accent);box-shadow:0 8px 28px #1126400e}
[data-interface=studio] form{display:grid;gap:var(--gap);border-top:1px solid var(--line);padding-top:var(--gap)}
form p{margin:.25rem 0}label{min-width:0}main label{display:block}p{margin:var(--gap) 0}
input,button,textarea,select{font:inherit;border:1px solid var(--line);border-radius:var(--radius,4px);padding:.48rem;max-width:100%;min-width:0}
main input:not([type=checkbox]),textarea{display:block;margin-top:.25rem;width:100%}
button{background:var(--accent);color:var(--on);font-weight:650;justify-self:start;cursor:pointer}
a{color:var(--accent)}:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
h1,h2{font-size:clamp(1.12rem,2vw,1.5rem);margin:0 0 var(--gap)}
table{width:100%;table-layout:fixed}td,th{padding:.5rem;border-bottom:1px solid var(--line);text-align:left;overflow-wrap:anywhere}
td{font-family:monospace}summary{cursor:pointer} [role=alert]{border-left:4px solid var(--accent);padding:.75rem}
@page{size:A4;margin:15mm}
@media print{header,form{display:none}body,main{background:white!important;color:black!important;box-shadow:none!important;border:0;max-width:100%}tr{break-inside:avoid}}
"""
_SCRIPT = """
(() => {
  const root=document.documentElement, system=matchMedia("(prefers-color-scheme: dark)");
  const choices=[...document.querySelectorAll("header select")];
  function update(){
    const [lang,ui,theme,density]=choices.map(control=>control.value);
    root.lang=lang;
    root.dataset.interface=ui;
    root.dataset.tone=theme==="auto"?(system.matches?"dark":"light"):theme;
    root.dataset.density=ui==="studio"?density:"normal";
    choices[3].parentNode.hidden=ui!=="studio";
    for (const item of document.querySelectorAll("option[data-en]")) item.textContent=item.dataset[lang];
  }
  for(const control of choices){
    const key=control.dataset.key;
    try{
      const value=localStorage.getItem(key);
      if([...control.options].some(item=>item.value===value))control.value=value;
    }catch{}
    control.onchange=()=>{
      update();
      try{localStorage.setItem(key,control.value);}catch{}
    };
  }
  system.addEventListener("change",update);
  update();
})();
"""
_SETTINGS = (
    ("edwall.setup.language.v1", "Language", "Язык", (("en","English","English"),("ru","Русский","Русский"))),
    ("edwall.interface.v1", "Interface", "Интерфейс", (("atlas","Atlas","Atlas"),("eims","EIMS","EIMS"),("studio","Spatial Studio","Spatial Studio"))),
    ("edwall.setup.theme.v1", "Theme", "Тема", (("auto","System","Системная"),("light","Light","Светлая"),("dark","Dark","Тёмная"))),
    ("edwall.studio.density.v1", "Density", "Плотность", (("normal","Regular","Обычная"),("compact","Compact","Компактная"))),
)


def _digest(text):
    return b64encode(sha256(text.encode()).digest()).decode()


def window(product, content, light, dark):
    style = _STYLE.replace("LIGHT", light).replace("DARK", dark)
    controls = []
    for key, en, ru, choices in _SETTINGS:
        options = "".join(f'<option value="{value}" data-en="{a}" data-ru="{b}">{a}</option>'
                          for value, a, b in choices)
        controls.append(f'<label>{words(en, ru)}<select data-key="{key}">{options}</select></label>')
    title = "EDWall " + escape(product)
    page = ('<!doctype html><html lang="en"><meta charset="utf-8"><title>' + title +
            '</title><style>' + style + '</style><body><header><strong>' + title + '</strong>' +
            "".join(controls) + '</header>' + content + '<script>' + _SCRIPT + '</script></body></html>')
    policy = ("default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'; "
              f"style-src 'sha256-{_digest(style)}'; script-src 'sha256-{_digest(_SCRIPT)}'")
    return page.encode(), policy
