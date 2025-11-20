import json
import re
from typing import Dict, Any, List, Union

from asteval import Interpreter
from fastapi import APIRouter, HTTPException, Body, Depends
from pydantic import BaseModel, ValidationError

from src.core.middleware.auth import get_current_user
from src.models.user_auth import AuthUser
from src.database.duckdb_raw_data import duckdb_raw_data_manager
from src.models.base import PyObjectId
from src.models.base_response import BaseResponse

router = APIRouter(prefix="/compute", tags=["KPI Compute"])


class KpiComputeRequest(BaseModel):
    service_id: PyObjectId  # Using PyObjectId for MongoDB compatibility
    query: Dict[str, Any]  # JSON AST representation


class ASTProcessor:
    def __init__(self, session):
        # session parameter is kept for compatibility but not used
        self.aggregations = []
        self.symbol_map = {}
        self.counter = 0
        self.supported_functions = ["SUM", "AVG", "COUNT", "MAX", "MIN"]

    def process_ast_node(self, node: Dict[str, Any]) -> str:
        """
        Recursively process AST nodes and return placeholder strings for evaluation.
        """
        node_type = node.get("type")

        if node_type == "Literal":
            return str(node["value"])

        elif node_type == "Identifier":
            # This is a field reference, create a SUM aggregation
            field_name = node["name"]
            return self._create_aggregation("SUM", field_name)

        elif node_type == "CallExpression":
            # This is a function call like SUM(field)
            func_name = node["callee"]["name"].upper()
            if func_name not in self.supported_functions:
                raise HTTPException(status_code=400, detail=f"Unsupported function: {func_name}")

            if len(node["arguments"]) != 1:
                raise HTTPException(status_code=400, detail=f"Function {func_name} expects exactly one argument")

            arg = node["arguments"][0]
            if arg["type"] == "Identifier":
                field_name = arg["name"]
                return self._create_aggregation(func_name, field_name)
            elif arg["type"] == "Literal" and arg["value"] == "*":
                if func_name != "COUNT":
                    raise HTTPException(status_code=400, detail="The '*' argument is only supported for COUNT function")
                return self._create_count_all()
            else:
                raise HTTPException(status_code=400, detail=f"Invalid argument for {func_name}")

        elif node_type == "BinaryExpression":
            # Process left and right operands
            left = self.process_ast_node(node["left"])
            right = self.process_ast_node(node["right"])
            operator = node["operator"]

            # Return the expression with the operator
            return f"({left} {operator} {right})"

        elif node_type == "UnaryExpression":
            # Handle unary operations like -x
            operand = self.process_ast_node(node["argument"])
            operator = node["operator"]
            return f"{operator}{operand}"

        else:
            raise HTTPException(status_code=400, detail=f"Unsupported AST node type: {node_type}")

    def _create_aggregation(self, func_name: str, field_name: str) -> str:
        """
        Store aggregation info and return a placeholder.
        """
        placeholder = f"__var_{self.counter}__"
        self.aggregations.append({
            "placeholder": placeholder,
            "function": func_name,
            "field": field_name,
            "type": "field"
        })
        self.counter += 1
        return placeholder

    def _create_count_all(self) -> str:
        """
        Store count all info and return a placeholder.
        """
        placeholder = f"__var_{self.counter}__"
        self.aggregations.append({
            "placeholder": placeholder,
            "function": "COUNT",
            "field": "*",
            "type": "count_all"
        })
        self.counter += 1
        return placeholder

    def get_fields(self) -> list[str]:
        """
        Extracts all unique field names that were used in the AST
        after process_ast_node() has been called.
        Example output: ['revenue__income_', 'tax_collected']
        """
        fields = [
            agg["field"]
            for agg in self.aggregations
            if agg.get("type") == "field" and agg.get("field") != "*"
        ]
        return list(set(fields))


@router.post("/compute_formula", response_model=BaseResponse)
async def compute_kpi(
    request_body: str = Body(...),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Computes a KPI based on a formula AST and optional service IDs.
    Now fetches data from DuckDB instead of MariaDB.
    """
    try:
        try:
            parsed_data = json.loads(request_body)
            request = KpiComputeRequest(**parsed_data)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid JSON format in request body.")
        except ValidationError as e:
            raise HTTPException(status_code=422, detail=e.errors())

        # Process the AST to identify aggregations
        # Note: ASTProcessor doesn't need session anymore since we're using DuckDB directly
        processor = ASTProcessor(None)  # Pass None since it won't be used
        formula_string = processor.process_ast_node(request.query)

        if not processor.aggregations:
            raise HTTPException(
                status_code=400,
                detail="No aggregations found in formula."
            )

        # Directly execute aggregation queries on DuckDB using the same database
        service_id_str = str(request.service_id)
        
        # Use duckdb_raw_data_manager's database directly for aggregations
        with duckdb_raw_data_manager.get_connection() as duckdb_con:
            # Check if there's any data for this service
            count_result = duckdb_con.execute("""
                SELECT COUNT(*) 
                FROM raw_data 
                WHERE tenant_datasource_service_id = ?
            """, [service_id_str]).fetchone()[0]
            
            if count_result == 0:
                return BaseResponse(
                    status=True,
                    message="No data found for the given criteria.",
                    data={"result": None}
                )
            
            aggregation_results = {}
            for agg in processor.aggregations:
                placeholder = agg["placeholder"]
                func_name = agg["function"]
                field_name = agg["field"]

                if agg["type"] == "count_all":
                    # Count all data items in the JSON arrays for this service
                    query = """
                    SELECT COUNT(*) as result
                    FROM raw_data,
                    json_each(cast(data_payload as json)) AS t
                    WHERE tenant_datasource_service_id = ?
                    """
                    result = duckdb_con.execute(query, [service_id_str]).fetchone()[0]
                else:
                    # Field aggregation - extract specific field from JSON and aggregate
                    # Normalize field name to match the stored data (replacing special chars with underscores)
                    # normalized_field_name = re.sub(r'[^a-zA-Z0-9_]', '_', field_name)
                    if '.' in field_name:
                        json_path = "$." + field_name.replace("'", "''")  # escape single quotes
                        json_expr = f"json_extract_string(json(t.value), '{json_path}')"
                    else:
                        normalized_field_name = re.sub(r'[^a-zA-Z0-9_]', '_', field_name)
                        json_expr = f"json_extract_string(json(t.value), '$.{normalized_field_name}')"
                    
                    # query = f"""
                    # SELECT {func_name}(CAST(t.value ->> '{normalized_field_name}' AS DOUBLE)) as result
                    # FROM raw_data,
                    # json_each(cast(data_payload as json)) AS t
                    # WHERE tenant_datasource_service_id = ?
                    # AND (t.value ->> '{normalized_field_name}') IS NOT NULL
                    # AND (t.value ->> '{normalized_field_name}') != 'null'
                    # """
                    # number_regex = r'^[+-]?[0-9]*\.?[0-9]+([eE][+-]?[0-9]+)?$'
                    query = f"""
                    SELECT {func_name}(TRY_CAST({json_expr} AS DOUBLE)) as result
                    FROM raw_data,
                    json_each(CAST(data_payload AS JSON)) AS t
                    WHERE tenant_datasource_service_id = ?
                    AND {json_expr} IS NOT NULL
                    AND {json_expr} != 'null'
                    AND TRY_CAST({json_expr} AS DOUBLE) IS NOT NULL
                    """
                    result = duckdb_con.execute(query, [service_id_str]).fetchone()[0]

                aggregation_results[placeholder] = result if result is not None else 0

        # Prepare evaluation environment
        aeval = Interpreter()
        for placeholder, value in aggregation_results.items():
            aeval.symtable[placeholder] = float(value)

        # Evaluate the formula
        try:
            final_result = aeval.eval(formula_string)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Error evaluating formula: {str(e)}")

        # Safely format the result
        if final_result is None:
            formatted_result = 0
        else:
            try:
                formatted_result = format(float(final_result), ".3f")
            except (TypeError, ValueError):
                formatted_result = 0

        # Prepare response data
        sql_values = {}
        for agg in processor.aggregations:
            placeholder = agg["placeholder"]
            display_name = f"{agg['function']}({agg['field']})"
            sql_values[display_name] = aggregation_results[placeholder]

        return BaseResponse(
            status=final_result is not None and final_result != 0,
            message="KPI computed successfully.",
            data={
                "result": formatted_result,
                "formula_evaluated": formula_string,
                "sql_values": sql_values,
                "total_records_processed": count_result,  # Using the actual count from the optimized query
                "total_data_items": count_result
            }
        )

    except HTTPException as e:
        raise e
    except Exception as e:
        # Log the actual error for debugging
        print(f"Unexpected error in compute_kpi: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")


@router.post("/quick_compute", response_model=str)
async def quick_compute_kpi(
    request: KpiComputeRequest,
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Computes a KPI based on a formula AST and returns just the result.
    Now fetches data from DuckDB instead of MariaDB.
    """
    try:

        # Process the AST to identify aggregations
        processor = ASTProcessor(None)  # Pass None since it won't be used
        formula_string = processor.process_ast_node(request.query)

        if not processor.aggregations:
            raise HTTPException(
                status_code=400,
                detail="No aggregations found in formula."
            )

        # Fetch raw data from DuckDB using the service ID (convert ObjectId to string)
        service_id_str = str(request.service_id)
        db_results = duckdb_raw_data_manager.get_raw_data_by_service(service_id_str)

        if not db_results:
            return 0

        # Directly execute aggregation queries on DuckDB using the same database
        service_id_str = str(request.service_id)
        
        # Use duckdb_raw_data_manager's database directly for aggregations
        with duckdb_raw_data_manager.get_connection() as duckdb_con:
            # Check if there's any data for this service
            count_result = duckdb_con.execute("""
                SELECT COUNT(*) 
                FROM raw_data 
                WHERE tenant_datasource_service_id = ?
            """, [service_id_str]).fetchone()[0]
            
            if count_result == 0:
                return 0
            
            aggregation_results = {}
            for agg in processor.aggregations:
                placeholder = agg["placeholder"]
                func_name = agg["function"]
                field_name = agg["field"]

                if agg["type"] == "count_all":
                    # Count all data items in the JSON arrays for this service
                    query = """
                    SELECT COUNT(*) as result
                    FROM raw_data,
                    json_each(cast(data_payload as json)) AS t
                    WHERE tenant_datasource_service_id = ?
                    """
                    result = duckdb_con.execute(query, [service_id_str]).fetchone()[0]
                else:
                    # Field aggregation - extract specific field from JSON and aggregate
                    # Normalize field name to match the stored data (replacing special chars with underscores)
                    # normalized_field_name = re.sub(r'[^a-zA-Z0-9_]', '_', field_name)
                    if '.' in field_name:
                        json_path = "$." + field_name.replace("'", "''")  # escape single quotes
                        json_expr = f"json_extract_string(json(t.value), '{json_path}')"
                    else:
                        normalized_field_name = re.sub(r'[^a-zA-Z0-9_]', '_', field_name)
                        json_expr = f"json_extract_string(json(t.value), '$.{normalized_field_name}')"
                    
                    # query = f"""
                    # SELECT {func_name}(CAST(t.value ->> '{normalized_field_name}' AS DOUBLE)) as result
                    # FROM raw_data,
                    # json_each(cast(data_payload as json)) AS t
                    # WHERE tenant_datasource_service_id = ?
                    # AND (t.value ->> '{normalized_field_name}') IS NOT NULL
                    # AND (t.value ->> '{normalized_field_name}') != 'null'
                    # """
                    # number_regex = r'^[+-]?[0-9]*\.?[0-9]+([eE][+-]?[0-9]+)?$'
                    query = f"""
                    SELECT {func_name}(TRY_CAST({json_expr} AS DOUBLE)) as result
                    FROM raw_data,
                    json_each(CAST(data_payload AS JSON)) AS t
                    WHERE tenant_datasource_service_id = ?
                    AND {json_expr} IS NOT NULL
                    AND {json_expr} != 'null'
                    AND TRY_CAST({json_expr} AS DOUBLE) IS NOT NULL
                    """
                    result = duckdb_con.execute(query, [service_id_str]).fetchone()[0]

                aggregation_results[placeholder] = result if result is not None else 0

        # Prepare evaluation environment
        aeval = Interpreter()
        for placeholder, value in aggregation_results.items():
            aeval.symtable[placeholder] = float(value)

        # Evaluate the formula
        try:
            final_result = aeval.eval(formula_string)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Error evaluating formula: {str(e)}")

        return format(final_result, ".2f")

    except HTTPException as e:
        raise e
    except Exception as e:
        # Log the actual error for debugging
        print(f"Unexpected error in quick_compute_kpi: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")

@router.get("/raw_data/{data_id}", status_code=200)
async def get_raw_data_by_id(
    data_id: str,
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Fetch a single row from the raw_data table by UUID and return proper JSON.
    """
    try:
        result = duckdb_raw_data_manager.get_raw_data_by_data_id(data_id)
        if not result:
            return BaseResponse(status=True, message="Data not found for the given data_id", data=None)
        else:
            return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def _compute_kpi_internal(request_body: str = Body(...)):
    """
    Computes a KPI based on a formula AST and optional service IDs.
    Now fetches data from DuckDB instead of MariaDB.
    """
    try:
        try:
            parsed_data = json.loads(request_body)
            if not isinstance(parsed_data, dict):
                raise HTTPException(status_code=400, detail="Request body must be a JSON object, not a primitive.")
            request = KpiComputeRequest(**parsed_data)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid JSON format in request body.")
        except ValidationError as e:
            raise HTTPException(status_code=422, detail=e.errors())

        # Process the AST to identify aggregations
        # Note: ASTProcessor doesn't need session anymore since we're using DuckDB directly
        processor = ASTProcessor(None)  # Pass None since it won't be used
        formula_string = processor.process_ast_node(request.query)

        if not processor.aggregations:
            # return "No aggregations found in formula."
            return 0

        # Fetch raw data from DuckDB using the service ID (convert ObjectId to string)
        service_id_str = str(request.service_id)
        db_results = duckdb_raw_data_manager.get_raw_data_by_service(service_id_str)

        if not db_results:
            # return "No data found for the given criteria."
            return 0

        # Directly execute aggregation queries on DuckDB using the same database
        service_id_str = str(request.service_id)

        # Use duckdb_raw_data_manager's database directly for aggregations
        with duckdb_raw_data_manager.get_connection() as duckdb_con:
            # Check if there's any data for this service
            count_result = duckdb_con.execute("""
                SELECT COUNT(*) 
                FROM raw_data 
                WHERE tenant_datasource_service_id = ?
            """, [service_id_str]).fetchone()[0]

            if count_result == 0:
                # return "No data found for the given criteria."
                return 0

            aggregation_results = {}
            for agg in processor.aggregations:
                placeholder = agg["placeholder"]
                func_name = agg["function"]
                field_name = agg["field"]

                if agg["type"] == "count_all":
                    # Count all data items in the JSON arrays for this service
                    query = """
                    SELECT COUNT(*) as result
                    FROM raw_data,
                    json_each(cast(data_payload as json)) AS t
                    WHERE tenant_datasource_service_id = ?
                    """
                    result = duckdb_con.execute(query, [service_id_str]).fetchone()[0]
                else:
                    # Field aggregation - extract specific field from JSON and aggregate
                    # Normalize field name to match the stored data (replacing special chars with underscores)
                    # normalized_field_name = re.sub(r'[^a-zA-Z0-9_]', '_', field_name)
                    if '.' in field_name:
                        json_path = "$." + field_name.replace("'", "''")  # escape single quotes
                        json_expr = f"json_extract_string(json(t.value), '{json_path}')"
                    else:
                        normalized_field_name = re.sub(r'[^a-zA-Z0-9_]', '_', field_name)
                        json_expr = f"json_extract_string(json(t.value), '$.{normalized_field_name}')"

                    # query = f"""
                    # SELECT {func_name}(CAST(t.value ->> '{normalized_field_name}' AS DOUBLE)) as result
                    # FROM raw_data,
                    # json_each(cast(data_payload as json)) AS t
                    # WHERE tenant_datasource_service_id = ?
                    # AND (t.value ->> '{normalized_field_name}') IS NOT NULL
                    # AND (t.value ->> '{normalized_field_name}') != 'null'
                    # """
                    # number_regex = r'^[+-]?[0-9]*\.?[0-9]+([eE][+-]?[0-9]+)?$'
                    query = f"""
                    SELECT {func_name}(TRY_CAST({json_expr} AS DOUBLE)) as result
                    FROM raw_data,
                    json_each(CAST(data_payload AS JSON)) AS t
                    WHERE tenant_datasource_service_id = ?
                    AND {json_expr} IS NOT NULL
                    AND {json_expr} != 'null'
                    AND TRY_CAST({json_expr} AS DOUBLE) IS NOT NULL
                    """
                    result = duckdb_con.execute(query, [service_id_str]).fetchone()[0]

                aggregation_results[placeholder] = result if result is not None else 0

        # Prepare evaluation environment
        aeval = Interpreter()
        for placeholder, value in aggregation_results.items():
            aeval.symtable[placeholder] = float(value)

        # Evaluate the formula
        try:
            final_result = aeval.eval(formula_string)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Error evaluating formula: {str(e)}")

        # Safely format the result
        if final_result is None:
            formatted_result = 0
        else:
            try:
                formatted_result = format(float(final_result), ".3f")
            except (TypeError, ValueError):
                formatted_result = 0

        # Prepare response data
        sql_values = {}
        for agg in processor.aggregations:
            placeholder = agg["placeholder"]
            display_name = f"{agg['function']}({agg['field']})"
            sql_values[display_name] = aggregation_results[placeholder]

        return formatted_result

    except HTTPException as e:
        raise e
    except Exception as e:
        # Log the actual error for debugging
        print(f"Unexpected error in compute_kpi: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")


# @router.delete("/clear_raw_data", response_model=BaseResponse)
# async def clear_raw_data():
#     """
#     Clears all data from the raw_data table in DuckDB.
#     This route calls the duckdb_raw_data_manager.delete_all_rows() function.
#     """
#     try:
#         # Call the delete_all_rows function from the DuckDB manager
#         duckdb_raw_data_manager.delete_all_rows()
#
#         return BaseResponse(
#             status=True,
#             message="All raw data successfully deleted from DuckDB.",
#             data={"deleted": True}
#         )
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"Error clearing raw data: {str(e)}")