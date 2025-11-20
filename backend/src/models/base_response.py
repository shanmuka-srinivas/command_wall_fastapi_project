from pydantic import BaseModel, Field
from typing import TypeVar, Generic, Optional, List

# Create a generic TypeVar. This will allow our BaseResponse
# to wrap any other Pydantic model or data type.
T = TypeVar('T')


class BaseResponse(BaseModel, Generic[T]):
    """
    A generic base response model for all API responses.

    Attributes:
        status (bool): The status of the response, True for success, False for failure.
        message (str): A message providing details about the response.
        data (Optional[T]): The actual data payload of the response. Can be any type.
    """
    status: bool = Field(..., description="The status of the response (True for success).")
    message: str = Field(..., description="A descriptive message for the response.")
    data: Optional[T] = Field(None, description="The data payload of the response.")

