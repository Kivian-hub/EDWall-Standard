"""Public Russian message catalogue shared by Desktop, Server and Portable."""
from src.translations import (
    adapters,
    common,
    discovery,
    exchange,
    forms,
    management,
    model,
    navigation,
    registers,
    server,
    setup,
    studio,
    ui,
)


def merge(*sections):
    messages = {}
    for section in sections:
        repeated = messages.keys() & section.keys()
        if repeated:
            raise ValueError(f"Duplicate translation keys: {sorted(repeated)}")
        messages.update(section)
    return messages


MESSAGES = merge(
    adapters.MESSAGES,
    common.MESSAGES,
    discovery.MESSAGES,
    exchange.MESSAGES,
    forms.MESSAGES,
    management.MESSAGES,
    model.MESSAGES,
    navigation.MESSAGES,
    registers.MESSAGES,
    server.MESSAGES,
    setup.MESSAGES,
    studio.MESSAGES,
    ui.MESSAGES,
)
