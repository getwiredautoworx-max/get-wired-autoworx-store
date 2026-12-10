/* Public catalogue price display; a zero stored quote-only price is never a retail price. */
(function(g){
  const label='Price On Request due to Limited Stock and Availability';
  g.gwQuotePrice=function(p){const s=p?.specifications;return s?.price_status==='QUOTE_REQUIRED'&&s?.price_display===label?label:'Price On Request'};
  g.gwCatalogueRef=function(p){const ref=p?.specifications?.['Catalogue reference'];return typeof ref==='string'&&/^GW(?:CA|AG|FP)-[0-9]{3}$/.test(ref)?ref:''};
})(window);
