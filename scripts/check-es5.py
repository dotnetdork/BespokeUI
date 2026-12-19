#!/usr/bin/env python3
"""Flags JavaScript and CSS the oldest TVs' browsers cannot run: Chromium 38
(webOS 3 and most of 4) and, best effort, WebKit 538.2 (webOS 2).

A rough check over launcher/index.html:
  - the inline <script>: let/const, arrow functions, classes, template
    literals, spread, for...of, default parameters, async/await, optional
    chaining, ** and a few newer built-ins;
  - the <style> and style="" CSS: custom properties, grid, gap, min()/max()/
    clamp(), aspect-ratio, sticky, inset, newer colour syntax and selectors,
    and animations, keyframes or filters without their -webkit- form, which
    Chromium 38 still needs;
  - for webOS 2's WebKit, which ignores unprefixed flexbox, transforms and
    transitions (measured by Glasshouse on a webOS 2.2.3 TV, its TV-RESEARCH.md):
    each of those without its -webkit- form in the same rule, a script setting
    style.transform or style.transition without the webkit one on the same
    line, and a WOFF2 font with no WOFF to fall back on (WebKit has no WOFF2
    before Safari 10).
Not a parser: it may need a look when it reports something. A page that
passes can still need a look on the TV (docs/DEVELOPING.md).
"""
import re
import sys

JS = [
    (r'\b(let|const)\s+[A-Za-z_$]', 'let/const'),
    (r'=>', 'arrow function'),
    (r'\bclass\s+[A-Za-z_$]', 'class'),
    (r'`', 'template literal'),
    (r'\.\.\.[A-Za-z_$\[]', 'spread/rest'),
    (r'\bfor\s*\([^)]*\bof\b', 'for...of'),
    (r'function\s*[A-Za-z_$]*\s*\([^)]*=', 'default parameter'),
    (r'\basync\s+function\b|\bawait\s', 'async/await'),
    (r'\?\.[A-Za-z_$(\[]|\?\?', 'optional chaining or ??'),
    (r'\*\*', 'exponent operator'),
    (r'\b(Promise\b|fetch\s*\(|Symbol\b|WeakMap\b|new\s+(Map|Set|WeakSet)\b|Object\.(assign|entries|values)\b|Array\.from|'
     r'\.(includes|startsWith|endsWith|padStart|padEnd|repeat|find|findIndex|closest|append|prepend|replaceWith)\(|'
     r'\b(requestIdleCallback|IntersectionObserver|ResizeObserver|URLSearchParams)\b)', 'newer built-in'),
    (r'\b(e|ev|evt|event)\.(key|code)\b', 'KeyboardEvent.key/code (Chrome 51): use keyCode'),
]
# Each needs its webkit form set on the same line or the one before (webOS 2).
JS_PAIRED = [('transform', 'webkitTransform'), ('transition', 'webkitTransition')]

CSS = [
    (r'var\(\s*--|(^|[;{\s])--[A-Za-z][\w-]*\s*:', 'custom property (Chrome 49)'),
    (r'display\s*:\s*(inline-)?grid', 'grid (Chrome 57)'),
    (r'(?<![-\w])(row-|column-)?gap\s*:', 'gap (Chrome 57 in grid, 84 in flex)'),
    (r'(?<![-\w.])(min|max|clamp)\(', 'min()/max()/clamp() (Chrome 79)'),
    (r'(?<![-\w])aspect-ratio\s*:', 'aspect-ratio (Chrome 88)'),
    (r'position\s*:\s*(-webkit-)?sticky', 'position: sticky (Chrome 56)'),
    (r'(?<![-\w])inset\s*:', 'inset (Chrome 87): use top/right/bottom/left'),
    (r'(?<![-\w])(place-items|place-content|place-self)\s*:', 'place-* (Chrome 59)'),
    (r'(?<![-\w])(backdrop-filter|mix-blend-mode|isolation|overscroll-behavior|scroll-behavior)\s*:', 'newer property'),
    (r'#[0-9a-fA-F]{8}\b|#[0-9a-fA-F]{4}\b', '#rgba or #rrggbbaa colour (Chrome 62)'),
    (r'(rgba?|hsla?)\([^)]*\s/\s', 'colour with " / " alpha (Chrome 65)'),
    (r'conic-gradient\(|(?<![-\w])env\(', 'newer function'),
    (r':(is|where|has|focus-visible|focus-within)\b', 'newer selector'),
]
# Each needs its -webkit- form in the same rule.
PAIRED = [('animation', 'animation (unprefixed from Chrome 43)'), ('filter', 'filter (unprefixed from Chrome 53)')]
PAIRED += [(p, p + ' (webOS 2 needs -webkit-)') for p in (
    'transform', 'transform-origin', 'transition', 'flex', 'flex-direction', 'flex-wrap', 'flex-flow', 'flex-grow',
    'flex-shrink', 'flex-basis', 'order', 'align-items', 'align-self', 'align-content', 'justify-content')]


def main(path):
    html = open(path, encoding='utf-8').read()
    lines = html.split('\n')
    found = []

    def line_of(pos):
        return html[:pos].count('\n') + 1

    # Every inline script, however its tag is written (<script defer>, <SCRIPT>...).
    # Skipped: a tag with src= (no code of its own; the file it names is checked on its own
    # run) and one whose type isn't JavaScript (JSON or a template, which the TV never runs).
    for m in re.finditer(r'<script\b([^>]*)>(.*?)</script\b[^>]*>', html, re.S | re.I):
        attrs = m.group(1)
        kind = re.search(r'(?<![\w-])type\s*=\s*["\']?([^"\'\s>]*)', attrs, re.I)
        if re.search(r'(?<![\w-])src\s*=', attrs, re.I) or (
                kind and kind.group(1).lower() not in ('', 'text/javascript', 'application/javascript')):
            continue
        start = line_of(m.start(2))
        before = ''
        for i, line in enumerate(m.group(2).split('\n')):
            code = re.sub(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"", "''", line)
            code = re.sub(r'//.*$', '', code)
            for rx, what in JS:
                if re.search(rx, code):
                    found.append((start + i, what))
            for prop, webkit in JS_PAIRED:
                if re.search(r'\.style\.' + prop + r'\s*=', code) and webkit not in code + before:
                    found.append((start + i, 'style.%s without style.%s (webOS 2)' % (prop, webkit)))
            before = code

    blocks = [(m.start(1), m.group(1)) for m in re.finditer(r'<style\b[^>]*>(.*?)</style\b[^>]*>', html, re.S | re.I)]
    blocks += [(m.start(1), '{' + m.group(1) + '}') for m in re.finditer(r'\sstyle="([^"]*)"', html, re.I)]
    for at, css in blocks:
        # Comments blanked out, keeping line numbers.
        css = re.sub(r'/\*.*?\*/', lambda c: re.sub(r'[^\n]', ' ', c.group(0)), css, flags=re.S)
        for rx, what in CSS:
            for h in re.finditer(rx, css, re.M):
                found.append((line_of(at + h.start()), what))
        plain_kf = [(k.start(), k.end()) for k in re.finditer(r'@keyframes\s+[\w-]+\s*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}', css)]
        for rule in re.finditer(r'\{([^{}]*)\}', css):
            body = rule.group(1)
            if any(a < rule.start() < b for a, b in plain_kf):
                continue
            for prop, what in PAIRED:
                plain = re.search(r'(?<![-\w])' + prop + r'\s*:', body)
                if plain and not re.search(r'-webkit-' + prop + r'\s*:', body):
                    found.append((line_of(at + rule.start(1) + plain.start()), what + ' without -webkit-' + prop))
            flex = re.search(r'(?<![-\w])display\s*:\s*(inline-)?flex\b', body)
            if flex and not re.search(r'display\s*:\s*-webkit-(inline-)?(flex|box)\b', body):
                found.append((line_of(at + rule.start(1) + flex.start()), 'display: flex without display: -webkit-flex (webOS 2)'))
            woff2 = re.search(r"format\(\s*['\"]?woff2", body)
            if woff2 and not re.search(r"format\(\s*['\"]?(woff|truetype|opentype)['\"]?\s*\)", body):
                found.append((line_of(at + rule.start(1) + woff2.start()), 'WOFF2 font with no WOFF to fall back on (webOS 2)'))
        for kf in re.finditer(r'@keyframes\s+([\w-]+)', css):
            if not re.search(r'@-webkit-keyframes\s+' + re.escape(kf.group(1)) + r'\b', css):
                found.append((line_of(at + kf.start()), '@keyframes without @-webkit-keyframes'))

    for n, what in sorted(set(found)):
        print('%s:%d: %s: %s' % (path, n, what, lines[n - 1].strip()[:100]))
    print('%s: %d problem(s)' % (path, len(set(found))))
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else 'launcher/index.html'))
