// Prints the text of the first N pages of a PDF (macOS PDFKit). Used to confirm a document's title and quoted passage: director news confirm.
// usage: pdf_text <file.pdf> [pages=3]
import Foundation
import PDFKit

let args = CommandLine.arguments
guard args.count >= 2, let doc = PDFDocument(url: URL(fileURLWithPath: args[1])) else {
    FileHandle.standardError.write("cannot open PDF\n".data(using: .utf8)!); exit(1)
}
let n = min(doc.pageCount, args.count > 2 ? (Int(args[2]) ?? 3) : 3)
for i in 0..<n { print(doc.page(at: i)?.string ?? "") }
