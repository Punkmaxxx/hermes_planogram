-- unique item barcodes, blanks exempt (34 documented queued rows)
CREATE UNIQUE INDEX IF NOT EXISTS idx_product_upc
  ON product(upc) WHERE upc IS NOT NULL AND upc != '';
