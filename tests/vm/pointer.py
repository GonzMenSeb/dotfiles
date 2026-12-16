from tests.vm import vm


def move(x, y):
    vm.pointer(x, y)


def position():
    return vm.cursor()


def click(button="left"):
    if button != "left":
        raise ValueError(f"the VM pointer only presses the left button, not {button}")
    vm.pointer(*position(), click=True)
