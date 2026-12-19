import * as XLSX from "xlsx";
import * as fs from "fs";

XLSX.set_fs(fs); // readFile needs this in the ESM build

const workbook = XLSX.readFile("data.xlsx");
const sheet = workbook.Sheets[workbook.SheetNames[0]];
const rows = XLSX.utils.sheet_to_json(sheet, { header: 1 });

for (const row of rows.slice(1)) {
  console.log(row);
}
