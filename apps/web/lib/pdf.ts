import type { TDocumentDefinitions } from "pdfmake/interfaces";

/** Makes a PDF in the browser. The library and its font are big, so they load only now. */
export async function makePdf(document: TDocumentDefinitions): Promise<Blob> {
  const { default: pdfMake } = await import("pdfmake/build/pdfmake");
  // The library's own font has no signs such as → or ∈. This one does.
  const normal = address(new URL("dejavu-fonts-ttf/ttf/DejaVuSans.ttf", import.meta.url));
  const bold = address(new URL("dejavu-fonts-ttf/ttf/DejaVuSans-Bold.ttf", import.meta.url));
  pdfMake.addFonts({ DejaVu: { normal, bold, italics: normal, bolditalics: bold } });
  return pdfMake.createPdf(document).getBlob();
}

/** Next.js turns the links above into paths like "/_next/…". pdfmake needs the whole address. */
const address = (file: URL) => new URL(file.href, location.href).href;
