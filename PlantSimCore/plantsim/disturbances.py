"""Process disturbances."""
import math


class OU:
    """Ornstein-Uhlenbeck disturbance with mean 0."""

    def __init__(self, rng, sigma, tau, dt):
        self.rng, self.x = rng, 0.0
        self.a, self.s = math.exp(-dt / tau), sigma * math.sqrt(1 - math.exp(-2 * dt / tau))

    def __call__(self):
        self.x = self.a * self.x + self.s * self.rng.standard_normal()
        return self.x
