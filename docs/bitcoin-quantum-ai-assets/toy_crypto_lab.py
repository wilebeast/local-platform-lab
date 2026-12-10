#!/usr/bin/env python3
"""Three small classical teaching experiments; standard library only.

Not secp256k1, not BIP 340, not a quantum computer and not a Bitcoin attack.
The order-finding loop is classical. Grover amplitudes are simulated in Python.
"""

from fractions import Fraction
from math import gcd, isclose, sqrt

FIELD = 17
CURVE_A = 2
CURVE_B = 2
ORDER = 19
BASE = (5, 1)


def on_curve(point):
    if point is None:
        return True
    x, y = point
    return (y*y - x*x*x - CURVE_A*x - CURVE_B) % FIELD == 0


def add(left, right):
    """Toy elliptic-curve addition; None represents the identity point."""
    if left is None:
        return right
    if right is None:
        return left
    x1, y1 = left
    x2, y2 = right
    if x1 == x2 and (y1+y2) % FIELD == 0:
        return None
    if left == right:
        slope = (3*x1*x1 + CURVE_A) * pow(2*y1, -1, FIELD) % FIELD
    else:
        slope = (y2-y1) * pow(x2-x1, -1, FIELD) % FIELD
    x3 = (slope*slope-x1-x2) % FIELD
    y3 = (slope*(x1-x3)-y1) % FIELD
    return x3, y3


def multiply(scalar, point):
    if scalar < 0:
        raise ValueError("toy multiplier expects a nonnegative scalar")
    result = None
    while scalar:
        if scalar & 1:
            result = add(result, point)
        point = add(point, point)
        scalar >>= 1
    return result


def elliptic_curve_demo():
    secret = 7
    public = multiply(secret, BASE)
    assert public == (0, 6)
    assert multiply(ORDER, BASE) is None
    assert all(on_curve(multiply(i, BASE)) for i in range(ORDER))
    recovered = next(i for i in range(1, ORDER) if multiply(i, BASE) == public)
    assert recovered == secret

    # A hand-picked challenge demonstrates the Schnorr algebra only.
    # Real signatures derive the challenge from the message, commitment and key;
    # production BIP 340 also has nonce, parity, encoding and tagged-hash rules.
    nonce, challenge = 3, 4
    commitment = multiply(nonce, BASE)
    response = (nonce+challenge*secret) % ORDER
    assert response == 12
    assert multiply(response, BASE) == add(commitment, multiply(challenge, public))
    assert multiply((response+1) % ORDER, BASE) != add(commitment, multiply(challenge, public))

    # Reuse of the SAME nonce across different challenges leaks the secret.
    other_challenge = 5
    other_response = (nonce+other_challenge*secret) % ORDER
    leaked = ((response-other_response) * pow((challenge-other_challenge) % ORDER, -1, ORDER)) % ORDER
    assert leaked == secret
    print("1. Toy curve: y^2 = x^3 + 2x + 2 (mod 17), G=(5, 1), order=19")
    print(f"   d={secret} -> Q={public}; tiny classical enumeration recovers d={recovered}")
    print(f"   Toy Schnorr: R={commitment}, e={challenge}, s={response}; sG=R+eQ verified")
    print(f"   Same nonce reused: d={leaked} recovered from two toy responses")


def period_demo():
    modulus, base = 15, 2
    # Classical enumeration, NOT Shor's quantum order-finding subroutine.
    period = next(r for r in range(1, modulus) if pow(base, r, modulus) == 1)
    assert period == 4
    half = pow(base, period//2, modulus)
    factors = sorted([gcd(half-1, modulus), gcd(half+1, modulus)])
    assert factors == [3, 5] and factors[0]*factors[1] == modulus
    print("2. Classical illustration of the factoring reduction")
    print(f"   2^x mod 15 for x=0..4: {[pow(base, x, modulus) for x in range(5)]}")
    print(f"   period={period}; gcd(4-1,15)=3; gcd(4+1,15)=5; factors={factors}")


def grover_step(amplitudes, marked):
    """Simulated phase oracle then reflection about the mean.

    marked is supplied for this tiny illustration. Building a reversible oracle
    from a real predicate and paying its circuit cost are separate tasks.
    """
    phased = [(-value if i == marked else value) for i, value in enumerate(amplitudes)]
    average = sum(phased)/len(phased)
    return [2*average-value for value in phased]


def grover_demo():
    size, marked = 8, 5
    amplitudes = [1/sqrt(size)]*size
    expected = [Fraction(1, 8), Fraction(25, 32), Fraction(121, 128), Fraction(169, 512)]
    print("3. Classical simulation of Grover amplitude amplification (N=8, one marked state)")
    for iteration, probability in enumerate(expected):
        assert isclose(sum(value*value for value in amplitudes), 1, abs_tol=1e-12)
        assert isclose(amplitudes[marked]**2, float(probability), abs_tol=1e-12)
        print(f"   iterations={iteration}: marked-state probability={float(probability):.8f} ({probability})")
        amplitudes = grover_step(amplitudes, marked)
    assert expected[2] > expected[3]  # More iterations do not always improve success.


def main():
    elliptic_curve_demo()
    period_demo()
    grover_demo()
    print("All teaching checks passed. No real keys, networks or quantum hardware were used.")


if __name__ == "__main__":
    main()
