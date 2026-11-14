import uuid
from typing import Generic, Optional, Sequence, Type, TypeVar

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import Base
from app.models.mixins import UsuarioMixin

ModelType = TypeVar("ModelType", bound=Base)
CreateSchemaType = TypeVar("CreateSchemaType", bound=BaseModel)
UpdateSchemaType = TypeVar("UpdateSchemaType", bound=BaseModel)


class BaseRepository(Generic[ModelType, CreateSchemaType, UpdateSchemaType]):
    """
    Repositório genérico assíncrono (SQLAlchemy 2.0) com isolamento multiusuário
    (`usuario_id`) e suporte nativo a atualizações parciais via Pydantic V2.
    """

    def __init__(self, model: Type[ModelType], session: AsyncSession) -> None:
        self.model = model
        self.session = session

    @property
    def usuario_id(self) -> Optional[uuid.UUID]:
        return self.session.info.get("usuario_id")

    def _aplicar_filtro_usuario(self, stmt):
        uid = self.usuario_id
        if uid is not None and issubclass(self.model, UsuarioMixin):
            stmt = stmt.where(self.model.usuario_id == uid)  # type: ignore[attr-defined]
        return stmt

    async def get_by_id(self, obj_id: int) -> Optional[ModelType]:
        stmt = select(self.model).where(self.model.id == obj_id)  # type: ignore[attr-defined]
        stmt = self._aplicar_filtro_usuario(stmt)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_all(self, skip: int = 0, limit: int = 100) -> Sequence[ModelType]:
        stmt = select(self.model)
        stmt = self._aplicar_filtro_usuario(stmt)
        stmt = stmt.offset(skip).limit(limit)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def create(self, schema: CreateSchemaType) -> ModelType:
        dados = schema.model_dump()
        uid = self.usuario_id
        if uid is not None and issubclass(self.model, UsuarioMixin):
            dados["usuario_id"] = uid
        db_obj = self.model(**dados)
        self.session.add(db_obj)
        await self.session.commit()
        await self.session.refresh(db_obj)
        return db_obj

    async def update_partial(
        self, db_obj: ModelType, schema: UpdateSchemaType
    ) -> ModelType:
        update_data = schema.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_obj, field, value)

        self.session.add(db_obj)
        await self.session.commit()
        await self.session.refresh(db_obj)
        return db_obj

    async def delete(self, db_obj: ModelType) -> None:
        await self.session.delete(db_obj)
        await self.session.commit()
