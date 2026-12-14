import abc


class AbstractValveController(abc.ABC):
    @abc.abstractmethod
    def switch_valve(self, channel: int, state: bool) -> None:
        pass

    @abc.abstractmethod
    def read_valve_state(self, channel: int) -> bool:
        pass

    @abc.abstractmethod
    def close(self) -> None:
        pass


class AbstractMassFlowController(abc.ABC):
    @abc.abstractmethod
    def set_flow(self, channel: int, flow: float) -> None:
        pass

    @abc.abstractmethod
    def read_is_flow(self, channel: int) -> float:
        pass

    @abc.abstractmethod
    def read_set_flow(self, channel: int) -> float:
        pass


class AbstractPressureSensor(abc.ABC):
    @abc.abstractmethod
    def read_pressure(self, channel: int) -> float | None:
        pass

    @abc.abstractmethod
    def close(self) -> None:
        pass

    @property
    @abc.abstractmethod
    def channels(self) -> int:
        pass
