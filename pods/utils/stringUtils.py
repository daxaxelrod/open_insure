import secrets
import string


def random_string_generator(str_size=32, allowed_chars=string.ascii_letters):
    # secrets (CSPRNG), not random (Mersenne Twister): this generates invite tokens
    return "".join(secrets.choice(allowed_chars) for _ in range(str_size))
