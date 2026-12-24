"""Evidence for human review of submitted answers."""
from functools import lru_cache
import re
import numpy as np

from ..speech.review import tokens
from .local_minilm import LocalMiniLM


@lru_cache(maxsize=1)
def encoder():
    try:
        return LocalMiniLM()
    except (ImportError,OSError,ValueError):
        return None


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?।])\s+|\n+",text) if s.strip()]


def terminology(text):
    # Preserve programming-language punctuation and expand spoken abbreviations.
    text = re.sub(r"(?i)\bc\+\+(?!\+)", "cplusplus", text)
    text = re.sub(r"(?i)\bc#", "csharp", text)
    text = re.sub(r"(?i)\b(does|do|is|are|can|will|has)n['\u2019]t\b", r"\1 not", text)
    words = " ".join(tokens(text))
    for phrase, name in (("first in first out","fifo"), ("last in first out","lifo"),
                         ("f i f o","fifo"), ("l i f o","lifo"), ("s q l","sql"),
                         ("c plus plus","cplusplus"), ("c sharp","csharp"),
                         ("a p i","api"), ("structured query language","sql"),
                         ("application programming interface","api")):
        words = re.sub(r"\b"+phrase+r"\b", name, words)
    return words


def conflict(reference, answer):
    a,b = set(terminology(reference).split()),set(terminology(answer).split())
    shared = (a & b) - set("the is it a an in of and to are this for".split())
    if not shared and ((a == {"fifo"} and b == {"lifo"}) or (a == {"lifo"} and b == {"fifo"})):
        return "Opposing terms"
    if not shared:
        return None
    negative = {"not","never","cannot","doesnt","isnt","cant","without","no"}
    if bool(a & negative) != bool(b & negative):
        return "Different negation"
    for x,y in [("fifo","lifo"),("first","last"),("increases","decreases"),
                ("true","false"),("always","sometimes"),("accepts","rejects")]:
        if (x in a-b and y in b-a) or (y in a-b and x in b-a):
            return "Opposing terms"
    return None


def analyze(question, answer, reference, concepts):
    words = tokens(answer)
    if not words:
        raise ValueError("No readable answer.")
    lines = sentences(answer)
    refs = sentences(reference)
    if len(lines)+len(refs)>300:
        raise ValueError("Too many sentences for one review.")
    grammar = re.findall(r"\b(?:they|we|you)\s+is\b|\b(?:he|she|it|I)\s+are\b|\bI\s+is\b",
                         answer,flags=re.I)
    result = dict(word_count=len(words),unique_words=len(set(words)),sentences=len(lines),
                  agreement_checks=grammar[:12], model=None, relevance=None, similarity=None,
                  continuity=None, concepts=[], conflicts=[])
    matrix = None
    model = encoder()
    if model is not None:
        matrix = model.encode([question,answer,reference,*lines,*concepts])
    if matrix is not None:
        result["model"] = "all-MiniLM-L6-v2"
        result["relevance"] = round(float(matrix[0]@matrix[1]),3)
        result["similarity"] = round(float(matrix[2]@matrix[1]),3)
        evidence = matrix[3:3+len(lines)]
        if len(lines)>1:
            result["continuity"] = round(float(np.mean(np.sum(evidence[1:]*evidence[:-1],axis=1))),3)
    clauses = [part.strip() for line in lines for part in
               re.split(r"(?i)\s*[,;]\s*(?=(?:but|while|whereas|not)\b)|\s+(?:but|whereas)\s+",line) if part.strip()]
    normalized = [" "+terminology(line)+" " for line in clauses]
    for i,concept in enumerate(concepts):
        needle = " "+terminology(concept)+" "
        matches = [j for j,line in enumerate(normalized) if needle in line]
        scores = evidence@matrix[3+len(lines)+i] if matrix is not None else None
        excerpt = clauses[matches[0]] if matches else None
        j = next((k for k,line in enumerate(lines) if excerpt in line),None) if matches else int(np.argmax(scores)) if scores is not None else None
        score = round(float(scores[j]),3) if scores is not None else None
        status = "Exact phrase" if matches else "Possible paraphrase" if score is not None and score>=.55 else "No clear match"
        if matches and concept.strip().casefold() not in excerpt.casefold():
            status = "Equivalent terminology"
        if matches and any(conflict(concept,clauses[k]) for k in matches) or (
                not matches and status=="Possible paraphrase" and conflict(concept,lines[j])):
            status = "Check wording"
        result["concepts"].append(dict(concept=concept,status=status,similarity=score,
                                       excerpt=lines[j][:600] if j is not None and status!="No clear match" else None))
    for ref in refs:
        for line in clauses:
            reason = conflict(ref,line)
            if reason:
                result["conflicts"].append(dict(reason=reason,reference=ref[:400],answer=line[:400]))
                break
        if len(result["conflicts"])>=10:
            break
    return result
