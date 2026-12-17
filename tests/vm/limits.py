import unittest


def platform_limit(reason):
    def mark(test):
        test.platform_limit = reason
        return unittest.expectedFailure(test)

    return mark
