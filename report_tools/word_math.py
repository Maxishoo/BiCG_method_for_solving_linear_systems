"""Небольшие вспомогательные функции для редактируемых формул Word."""

from copy import deepcopy

from docx.oxml import OxmlElement
from docx.oxml.ns import qn


def text(value, plain=False):
    run = OxmlElement('m:r')
    properties = OxmlElement('m:rPr')
    style = OxmlElement('m:sty')
    style.set(qn('m:val'), 'p' if plain else 'i')
    properties.append(style)
    run.append(properties)
    fonts = OxmlElement('w:rPr')
    names = OxmlElement('w:rFonts')
    for name in ['ascii', 'hAnsi', 'eastAsia', 'cs']:
        names.set(qn('w:' + name), 'Cambria Math')
    fonts.append(names)
    size = OxmlElement('w:sz')
    size.set(qn('w:val'), '22')
    fonts.append(size)
    run.append(fonts)
    content = OxmlElement('m:t')
    content.set(qn('xml:space'), 'preserve')
    content.text = value
    run.append(content)
    return run


def append(parent, *parts):
    for part in parts:
        if isinstance(part, (tuple, list)):
            append(parent, *part)
        elif isinstance(part, str):
            parent.append(text(part))
        else:
            parent.append(deepcopy(part))
    return parent


def script(value, sub=None, sup=None):
    tag = 'm:sSubSup' if sub is not None and sup is not None else 'm:sSub' if sub is not None else 'm:sSup'
    node = OxmlElement(tag)
    node.append(append(OxmlElement('m:e'), value))
    if sub is not None:
        node.append(append(OxmlElement('m:sub'), sub))
    if sup is not None:
        node.append(append(OxmlElement('m:sup'), sup))
    return node


def frac(numerator, denominator):
    node = OxmlElement('m:f')
    node.append(append(OxmlElement('m:num'), numerator))
    node.append(append(OxmlElement('m:den'), denominator))
    return node


def brackets(value, left='(', right=')'):
    node = OxmlElement('m:d')
    properties = OxmlElement('m:dPr')
    for name, value_char in [('begChr', left), ('endChr', right)]:
        item = OxmlElement('m:' + name)
        item.set(qn('m:val'), value_char)
        properties.append(item)
    node.append(properties)
    node.append(append(OxmlElement('m:e'), value))
    return node


def lines(*rows):
    node = OxmlElement('m:eqArr')
    for row in rows:
        node.append(append(OxmlElement('m:e'), row))
    return node


def matrix(rows):
    node = OxmlElement('m:m')
    for row in rows:
        item = OxmlElement('m:mr')
        for value in row:
            item.append(append(OxmlElement('m:e'), value))
        node.append(item)
    return node


def add_equation(paragraph, parts):
    display = OxmlElement('m:oMathPara')
    properties = OxmlElement('m:oMathParaPr')
    alignment = OxmlElement('m:jc')
    alignment.set(qn('m:val'), 'center')
    properties.append(alignment)
    display.append(properties)
    display.append(append(OxmlElement('m:oMath'), parts))
    paragraph._p.append(display)
