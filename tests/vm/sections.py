def section(output, step):
    lines = output.splitlines()
    start = lines.index(step) + 1
    end = next((index for index in range(start, len(lines)) if not lines[index].startswith("  ")), len(lines))
    return [line for line in lines[start:end] if not line.startswith("  took ")]
