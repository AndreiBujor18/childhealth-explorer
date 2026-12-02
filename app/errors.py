"""Domain failures; only presentation code translates these to HTTP statuses."""


class InvalidQueryError(ValueError):
    pass


class UnknownIndicatorError(ValueError):
    pass


class UnknownAlgorithmError(ValueError):
    pass
