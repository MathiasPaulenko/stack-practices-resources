import ExcelJS from "exceljs";

// SheetJS has no streaming reader for xlsx: every read builds the full
// workbook object in memory, no matter how big the file. exceljs streams
// rows on top of the zip container — the Node answer for big files.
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
