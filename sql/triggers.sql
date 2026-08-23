CREATE OR REPLACE FUNCTION prevent_points_award_on_redeem()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.used_points > 0 THEN
        RETURN NULL;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS award_points_trigger ON orders;
CREATE TRIGGER award_points_trigger
BEFORE INSERT ON orders
FOR EACH ROW
EXECUTE FUNCTION prevent_points_award_on_redeem();
