"""Archetype of a deck from the decks whose CARDS it shares.

Nearest labeled decks by tf-idf cosine over mainboard card counts (basic lands
dropped). A label is returned only when all ``k`` nearest decks carry it, their
mean similarity clears ``min_sim``, and the label's colors fit the deck.

Why this and not `knn_classifier` (mean text embedding of the cards): measured
2026-12-29 on Standard, both score about 97% leave-one-out at 5/5 agreement, but
on decks that actually need a label the embedding vote was about half wrong in a
spot check (an Azorius Oculus list voted "Izzet Cauldron") while this one was
right or defensible on 24 of 26. Two reasons: card identity separates decks that
"read" alike, and neighbours are restricted to *clean* decks -- labeled, and
playing the colors their label names -- so a mislabeled cluster cannot outvote.

ponytail: brute-force sparse dot products, index rebuilt per run (about a
minute per format, mostly the SQL). Persist the index if something interactive
ever needs it.
"""
from collections import Counter, defaultdict

import numpy as np

from analysis.archetypes import is_junk

K = 5
MIN_SIM = 0.8

_GUILDS = {
    "azorius": "WU", "dimir": "UB", "rakdos": "BR", "gruul": "RG", "selesnya": "GW",
    "orzhov": "WB", "izzet": "UR", "golgari": "BG", "boros": "RW", "simic": "GU",
    "esper": "WUB", "grixis": "UBR", "jund": "BRG", "naya": "RGW", "bant": "GWU",
    "abzan": "WBG", "jeskai": "URW", "sultai": "BGU", "mardu": "RWB", "temur": "GUR",
    "mono white": "W", "mono blue": "U", "mono black": "B", "mono red": "R", "mono green": "G",
}
OFF_COLOR_LIMIT = 8     # cards of other colors on a mono-colored label; a splash is fewer


def label_colors(label):
    low = (label or "").lower().replace("-", " ")
    return next((v for k, v in _GUILDS.items() if low.startswith(k)), None)


def plays(colors, label):
    """Does the deck's color count fit the label? None when the label names no
    color. False when a named color has under 2 cards, or a "Mono X" label sits
    on a deck with OFF_COLOR_LIMIT+ cards of other colors ("Mono White Aggro" on
    a red-white deck). The off-color test is for mono labels only: two-color
    reanimator and cheat decks hold many cards they never cast (763 Legacy
    `Dimir Reanimator` decks failed it when it applied to every label)."""
    need = label_colors(label)
    if not need:
        return None
    # `colors` maps a card's color identity ("U", "BW", "WUBRG") to how many copies.
    if any(sum(q for ident, q in colors.items() if ch in ident) < 2 for ch in need):
        return False
    # A hybrid or five-color-identity card the label's colors can cast is not off-color
    # (Leyline of the Guildpact in Mono Green Devotion).
    off = sum(q for ident, q in colors.items() if not set(ident) & set(need))
    return len(need) > 1 or off < OFF_COLOR_LIMIT


_NAME_OF = {frozenset(v): k.title() for k, v in _GUILDS.items()}


def recolored(label, colors):
    """`label` with its color word swapped for the colors the deck plays, or None.

    "Dimir Murktide" on a blue-red list -> "Izzet Murktide". A color counts when
    4+ copies carry it. None when the label names no color, the deck's colors
    have no one-word name (four or five colors), or nothing would change."""
    low = (label or "").lower().replace("-", " ")
    word = next((k for k in _GUILDS if low.startswith(k + " ")), None)
    if not word:
        return None
    have = frozenset(ch for ch in "WUBRG"
                     if sum(q for ident, q in colors.items() if ch in ident) >= 4)
    name = _NAME_OF.get(have)
    if not name or have == frozenset(_GUILDS[word]):
        return None
    return f"{name} {label[len(word) + 1:]}"


class Index:
    """All decks of one format: card vectors, stored labels, copies per color identity."""

    def __init__(self, format_name, conn=None):
        from scipy.sparse import csr_matrix
        from sklearn.feature_extraction.text import TfidfTransformer
        from sklearn.preprocessing import normalize as l2

        from db.database import get_connection

        own = conn is None
        conn = conn or get_connection()
        try:
            rows = conn.execute(
                """
                SELECT d.id, d.archetype AS a, c.name AS n, dc.quantity AS q,
                       COALESCE(cd.color_identity, '') AS col, COALESCE(cd.type_line, '') AS tl
                FROM decks d JOIN events e ON e.id = d.event_id
                JOIN deck_cards dc ON dc.deck_id = d.id AND dc.is_sideboard = 0
                JOIN cards c ON c.id = dc.card_id
                LEFT JOIN card_data cd ON cd.name = c.name
                WHERE lower(e.format) = lower(?)
                """,
                (format_name,),
            ).fetchall()
        finally:
            if own:
                conn.close()
        cards = defaultdict(dict)
        self.label = {}
        self.colors = defaultdict(Counter)
        self._ident = {}
        for r in rows:
            self.label[r["id"]] = r["a"] or ""
            land = "Land" in r["tl"]
            if land and "Basic" in r["tl"]:
                continue
            cards[r["id"]][r["n"]] = r["q"]
            ident = "".join(ch for ch in r["col"] if ch in "WUBRG")
            if ident and not land:          # a land's identity says what it can tap for, not what the deck casts
                self.colors[r["id"]][ident] += r["q"]
                self._ident[r["n"]] = ident
        self.ids = list(cards)
        self.cards = cards
        self._vocab = {}
        R, C, V = [], [], []
        for ri, i in enumerate(self.ids):
            for n, q in cards[i].items():
                R.append(ri)
                C.append(self._vocab.setdefault(n, len(self._vocab)))
                V.append(q)
        if not self.ids:
            self.X = None
            self.clean = np.zeros(0, dtype=bool)
            return
        counts = csr_matrix((V, (R, C)), shape=(len(self.ids), len(self._vocab)))
        self._tfidf = TfidfTransformer(sublinear_tf=True).fit(counts)
        self.X = l2(self._tfidf.transform(counts))
        self.clean = np.array([self.is_clean(i) for i in self.ids])
        self._Xc = self.X[self.clean]
        # Vote on the crosswalked name: "Murktide Regent" / "Izzet Murktide" style synonyms
        # split a 5-neighbour vote and nothing gets relabeled (Modern, 2026-12-29).
        from analysis.label_crosswalk import apply_crosswalk
        self._Lc = np.array([apply_crosswalk(self.label[i], format_name)
                             for i in self.ids])[self.clean]
        self._row = {i: k for k, i in enumerate(self.ids)}
        self._clean_pos = {i: k for k, i in enumerate(np.array(self.ids)[self.clean])}

    def is_clean(self, deck_id):
        """Labeled, and the label's colors fit the deck (or it names none)."""
        lab = self.label[deck_id]
        return bool(lab) and not is_junk(lab) and plays(self.colors[deck_id], lab) is not False

    def neighbours(self, deck_id):
        """[(label, similarity)] of the K nearest clean decks, excluding itself."""
        if self.X is None or self._Xc.shape[0] <= K:
            return []
        sims = (self.X[self._row[deck_id]] @ self._Xc.T).toarray()[0]
        if deck_id in self._clean_pos:
            sims[self._clean_pos[deck_id]] = -1.0
        top = np.argpartition(-sims, K)[:K]
        top = top[np.argsort(-sims[top])]
        return [(str(self._Lc[t]), float(sims[t])) for t in top]

    def classify(self, deck_id, k=K, min_sim=MIN_SIM):
        """(label, mean_similarity) or None. Unanimous, similar, color-consistent."""
        nb = self.neighbours(deck_id)
        if len(nb) < k:
            return None
        labels = {lab for lab, _ in nb}
        mean = sum(s for _, s in nb) / len(nb)
        if len(labels) != 1 or mean < min_sim:
            return None
        label = labels.pop()
        if plays(self.colors[deck_id], label) is False:
            return None
        return label, round(mean, 3)

    def classify_cards(self, card_list, k=K, min_sim=MIN_SIM):
        """Same vote for a list that is not in the DB (a pasted deck).
        `card_list` is {card name: copies}, mainboard."""
        if self.X is None or self._Xc.shape[0] <= k:
            return None
        from scipy.sparse import csr_matrix
        from sklearn.preprocessing import normalize as l2

        cols = [(self._vocab[n], q) for n, q in card_list.items() if n in self._vocab]
        if not cols:
            return None
        row = csr_matrix(([q for _, q in cols], ([0] * len(cols), [c for c, _ in cols])),
                         shape=(1, len(self._vocab)))
        sims = (l2(self._tfidf.transform(row)) @ self._Xc.T).toarray()[0]
        top = np.argpartition(-sims, k)[:k]
        labels = {str(self._Lc[t]) for t in top}
        mean = float(sims[top].mean())
        if len(labels) != 1 or mean < min_sim:
            return None
        label = labels.pop()
        colors = Counter()
        for name, q in card_list.items():           # colors as the index knows the card
            ident = self._ident.get(name)
            if ident:
                colors[ident] += q
        if colors and plays(colors, label) is False:
            return None
        return label, round(mean, 3)


_INDEXES = {}


def classify_cards(card_list, format_name):
    """(label, similarity) or None for a pasted list. Builds the format's index on
    first use (tens of seconds, so call it off the UI thread) and keeps it for
    the life of the process."""
    key = (format_name or "").lower()
    if key not in _INDEXES:
        _INDEXES[key] = Index(key)
    return _INDEXES[key].classify_cards(card_list)
