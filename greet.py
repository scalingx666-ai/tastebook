def greet(name, *, special_names=("alice",), fallback_name="world", template="hi {name}"):
    target = name if name in special_names else fallback_name
    return template.format(name=target)
