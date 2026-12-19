import ExcelJS from "exceljs";

// SheetJS has no streaming reader for xlsx: the zip central directory sits
// at the end of the file, so every read inflates the whole workbook first.
// exceljs does stream rows — this is the Node answer for big files.
const reader = new ExcelJS.stream.xlsx.WorkbookReader("big.xlsx", {
  sharedStrings: "cache",
  worksheets: "emit",
});

let count = 0;
for await (const worksheet of reader) {
  for await (const row of worksheet) {
    count += 1; // replace with your row handler; row.values is 1-based
  }
  break; // first sheet only
}
console.log(`streamed ${count} rows`);
