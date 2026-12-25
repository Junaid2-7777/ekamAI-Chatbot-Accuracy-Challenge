"""Only user-specified constraints can persist past the active request."""

from dataclasses import dataclass, replace


@dataclass(frozen=True, slots=True, repr=False)
class Frame:
    topic: str = ""
    operation: str = ""
    slots: tuple[tuple[str, str], ...] = ()

    def get(self, key: str, default=None):
        return dict(self.slots).get(key, default)

    def edit(self, **changes) -> "Frame":
        slots = dict(self.slots)
        for key, value in changes.items():
            if value is None:
                slots.pop(key, None)
            else:
                slots[key] = str(value)
        return replace(self, slots=tuple(slots.items()))

    def switch(self, topic: str, operation: str | None = None) -> "Frame":
        if self.topic != topic:
            return Frame(topic, operation or "")
        return replace(self, operation=operation or self.operation)


EMPTY = Frame()
