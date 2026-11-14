import ast

p = r"D:\ERP_EDUCATION\custom_addons\test_addon\__manifest__.py"

with open(p, "rb") as f:
    content = f.read()

print("FIRST BYTES:", repr(content[:10]))

for encoding in ["utf-8", "utf-8-sig"]:
    print("\nCHECK:", encoding)
    try:
        data = content.decode(encoding)
        manifest = ast.literal_eval(data)
        print("RESULT: OK")
        print("MODULE NAME:", manifest.get("name"))
        print("INSTALLABLE:", manifest.get("installable"))
        print("APPLICATION:", manifest.get("application"))
    except Exception as e:
        print("ERROR:", repr(e))
