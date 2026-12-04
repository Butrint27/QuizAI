CREATE FUNCTION quizai_valid_options(value jsonb) RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
 SELECT CASE WHEN jsonb_typeof(value)='array' AND jsonb_array_length(value)=4 THEN
 (SELECT count(*)=4 AND count(DISTINCT item->>'id')=4 AND count(DISTINCT lower(btrim(item->>'text')))=4
 AND bool_and(item->>'id' IN ('A','B','C','D') AND jsonb_typeof(item->'text')='string' AND length(btrim(item->>'text'))>0)
 FROM jsonb_array_elements(value) item) ELSE false END
$$;
CREATE FUNCTION quizai_valid_scale(value jsonb) RETURNS boolean LANGUAGE plpgsql IMMUTABLE AS $$
DECLARE band jsonb; previous numeric := 101; minimum numeric; points numeric; labels text[] := '{}'; label text;
BEGIN
 IF jsonb_typeof(value)<>'array' OR jsonb_array_length(value)<2 OR jsonb_array_length(value)>30 THEN RETURN false; END IF;
 FOR band IN SELECT * FROM jsonb_array_elements(value) LOOP
   minimum := (band->>'minimum')::numeric; points := (band->>'points')::numeric; label := btrim(band->>'letter');
   IF minimum IS NULL OR points IS NULL OR label IS NULL OR label='' OR minimum<0 OR minimum>100 OR minimum>=previous OR points<0 OR points>4 OR label=ANY(labels) THEN RETURN false; END IF;
   labels := array_append(labels,label); previous := minimum;
 END LOOP;
 RETURN previous=0;
EXCEPTION WHEN OTHERS THEN RETURN false;
END
$$;
