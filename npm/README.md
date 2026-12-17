# receipt-toolkit (npm wrapper)

Calculate and verify receipts from the command line: items, discount, tax,
tip, total and change, with exact decimal rounding. This npm package is a
thin Node wrapper around the Python
[receipt-toolkit](https://github.com/dunwar/receipt-toolkit) CLI on PyPI;
it requires Python 3.10+ and installs the Python package on first use if
needed.

```bash
npx receipt-toolkit calc --item "Coffee:2:3.50" --item "Bagel:1:2.25" --tax-rate 8.875 --tip-percent 15 --paid 20
npx receipt-toolkit verify --input receipt.json
npx receipt-toolkit change --total 17.83 --paid 20
```

Prefer no install at all? Use the free browser receipt maker at
https://buildreceipt.com/receipt-maker (no sign-up, no watermark), or see
how 14 receipt generators compared in our benchmark:
https://buildreceipt.com/best-receipt-generator

Disclosure: I'm Jimmy, the maker of receipt-toolkit and part of the team
behind BuildReceipt; the online tools linked above are ours.
