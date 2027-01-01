"""Printed lines put together to one text, the same way for every list."""
import re

def on(a, b):
    """The text a and the next printed line b. What is divided at the end of a line comes together again: "post-" and "operative", "634-" and "638", "and/" and "or";
    "pre-" and "and post-operative" stay two words, and a dash with a space in front of it keeps the one behind it."""
    whole = re.search(r'\w[-–—]$', a) and re.match(r'(?!(?:and|or|to)\b)\w', b) or re.search(r'\w/$', a) and re.match(r'\w', b) or re.search(r'\w$', a) and re.match(r'/\w', b)
    return a + b if whole or not a else a + ' ' + b

def raised(text):
    """Raised letters stay with their number. Some issues of a document print them a hair's breadth away from it, and pdftotext then says "1 st"."""
    return re.sub(r'(?<=1) (?=st\b)|(?<=2) (?=nd\b)|(?<=3) (?=rd\b)|(?<=\d) (?=th\b)', '', text)
