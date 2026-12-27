"""Printed lines put together to one text, the same way for every list."""
import re

def on(a, b):
    """The text a and the next printed line b. What is divided at the end of a line comes together again: "post-" and "operative", "634-" and "638", "and/" and "or";
    "pre-" and "and post-operative" stay two words, and a dash with a space in front of it keeps the one behind it."""
    whole = re.search(r'\w[-–—]$', a) and re.match(r'(?!(?:and|or|to)\b)\w', b) or re.search(r'\w/$', a) and re.match(r'\w', b) or re.search(r'\w$', a) and re.match(r'/\w', b)
    return a + b if whole or not a else a + ' ' + b
