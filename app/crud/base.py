from sqlalchemy.orm import Session


def get_all(db: Session, model):
    return db.query(model).all()
