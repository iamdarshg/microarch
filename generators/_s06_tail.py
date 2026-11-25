def main():
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    root_uuid = K.uid(PROJECT + "|root")
    sch = K.Sch(PROJECT, sheet_path=f"/{SHEET}",
                title_block={
                    "title": "Wi-Fi 5 + Bluetooth 5.4 (AP6256)",
                    "rev": "A",
                    "company": "",
                    "comment1": "small-board / RK3562 2GiB 8GB",
                    "comment2": "SDIO 1.8V SDR104, BT UART1, 37.4MHz, U.FL",
                },
                paper="A2", root_uuid=root_uuid)
    build(sch)
    sch.assert_no_foreign("06_wifi")
    out = os.path.join(ROOT, "kicad", PROJECT)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, SHEET), "w", encoding="utf-8") as fh:
        fh.write(sch.render())
    print("wrote", os.path.join(out, SHEET))
    return 0


if __name__ == "__main__":
    sys.exit(main())
