# 拆分评价单元

import arcpy

if __name__ == '__main__':
    first_unit = arcpy.GetParameterAsText(0)
    county_name = arcpy.GetParameterAsText(1) if arcpy.GetParameterAsText(1) else ""
    qinshi_raster = arcpy.GetParameterAsText(2)  # 主导限制因素原始栅格
    remap = arcpy.GetParameterAsText(3)
    sanpu_toolbox = arcpy.GetParameterAsText(4)
    output_unit = arcpy.GetParameterAsText(5)

    arcpy.AddMessage("载入三普工具箱")
    arcpy.ImportToolbox(sanpu_toolbox)

    arcpy.AddMessage("重分类")
    reclassified_qinshi = f"{county_name}_重分类"
    arcpy.ddd.Reclassify(
        in_raster=qinshi_raster,
        reclass_field="VALUE",
        remap=remap,
        out_raster=reclassified_qinshi,
        missing_values="NODATA"
    )

    arcpy.AddMessage("平滑滤波1")
    filter_qinshi1 = f"{county_name}_滤波1"
    filter_qinshi1_out_raster = arcpy.sa.MajorityFilter(
        in_raster=reclassified_qinshi,
        number_neighbors="EIGHT",
        majority_definition="MAJORITY"
    )
    filter_qinshi1_out_raster.save(filter_qinshi1)

    arcpy.AddMessage("平滑滤波2")
    filter_qinshi2 = f"{county_name}_滤波2"
    filter_qinshi2_out_raster = arcpy.sa.MajorityFilter(
        in_raster=filter_qinshi1,
        number_neighbors="EIGHT",
        majority_definition="MAJORITY"
    )
    filter_qinshi2_out_raster.save(filter_qinshi2)

    arcpy.AddMessage("边界清理1")
    boundary_clean1 = f"{county_name}_边界清理1"
    boundary_clean1_out_raster = arcpy.sa.BoundaryClean(
        in_raster=filter_qinshi2,
        sort_type="NO_SORT",
        number_of_runs="TWO_WAY"
    )
    boundary_clean1_out_raster.save(boundary_clean1)

    arcpy.AddMessage("边界清理2")
    boundary_clean2 = f"{county_name}_边界清理2"
    boundary_clean2_out_raster = arcpy.sa.BoundaryClean(
        in_raster=boundary_clean1,
        sort_type="NO_SORT",
        number_of_runs="TWO_WAY"
    )
    boundary_clean2_out_raster.save(boundary_clean2)

    arcpy.AddMessage("栅格转面")
    qinshi_raster_to_polygon = f"{county_name}_栅格转面"
    arcpy.conversion.RasterToPolygon(
        in_raster=boundary_clean2,
        out_polygon_features=qinshi_raster_to_polygon,
        simplify="NO_SIMPLIFY",
        raster_field="Value",
        create_multipart_features="SINGLE_OUTER_PART",
        max_vertices_per_feature=None
    )

    arcpy.AddMessage("循环消除")
    qinshi_eliminate = f"{county_name}_循环消除"
    arcpy.SanpuToolBox.EliminateLoop(
        in_feature=qinshi_raster_to_polygon,
        area_threshold=50000,
        max_loop=25,
        out_feature=qinshi_eliminate
    )

    arcpy.AddMessage("平滑面")
    qinshi_smooth = f"{county_name}_平滑面"
    arcpy.cartography.SmoothPolygon(
        in_features=qinshi_eliminate,
        out_feature_class= qinshi_smooth,
        algorithm="PAEK",
        tolerance="500 Meters",
        endpoint_option="FIXED_ENDPOINT",
        error_option="RESOLVE_ERRORS",
        in_barriers=None
    )

    arcpy.AddMessage("栅格转点")
    qinshi_points = f"{county_name}_分级点"
    arcpy.conversion.RasterToPoint(
        in_raster=boundary_clean2,
        out_point_features=qinshi_points,
        raster_field="Value"
    )

    arcpy.AddMessage("提取单元最大值最小值")
    qinshi_unit_maxmin = f"{county_name}_单元最值"
    arcpy.analysis.SpatialJoin(
        target_features=first_unit,
        join_features=qinshi_points,
        out_feature_class=qinshi_unit_maxmin,
        join_operation="JOIN_ONE_TO_ONE",
        join_type="KEEP_ALL",
        field_mapping=rf'qmax "qmax" true true false 4 Long 0 0,Max,#,{qinshi_points},grid_code,-1,-1;qmin "qmin" true true false 255 Long 0 0,Min,#,{qinshi_points},grid_code,-1,-1',
        match_option="INTERSECT",
        search_radius=None,
        distance_field_name="",
        match_fields=None
    )

    arcpy.AddMessage("计算评价单元极差")
    arcpy.management.CalculateField(
        in_table=qinshi_unit_maxmin,
        field="qdelta",
        expression="!qmax! - !qmin!",
        expression_type="PYTHON3",
        code_block="",
        field_type="LONG",
        enforce_domains="NO_ENFORCE_DOMAINS"
    )

    arcpy.AddMessage("提取拆分目标")
    split_aim = f"{county_name}_拆分目标"
    arcpy.analysis.Select(
        in_features=qinshi_unit_maxmin,
        out_feature_class=split_aim,
        where_clause="qdelta >= 3"
    )

    arcpy.AddMessage("提取不拆分目标")
    not_split_aim = f"{county_name}_不拆分目标"
    arcpy.analysis.Select(
        in_features=qinshi_unit_maxmin,
        out_feature_class=not_split_aim,
        where_clause="qdelta < 3"
    )

    arcpy.AddMessage("获取指定区域的拆分分界线")
    target_split_line=f"{county_name}_目标分割线"
    arcpy.analysis.Clip(
        in_features=qinshi_smooth,
        clip_features=split_aim,
        out_feature_class=target_split_line,
        cluster_tolerance=None
    )

    arcpy.AddMessage("得到评价单元分割线")
    qinshi_border = f"{county_name}_分级线"
    arcpy.management.FeatureToLine(
        in_features=f"{target_split_line};{split_aim}",
        out_feature_class=qinshi_border,
        cluster_tolerance=None,
        attributes="NO_ATTRIBUTES"
    )

    arcpy.AddMessage("得到拆分结果")
    qinshi_split_res = f"{county_name}_拆分结果"
    arcpy.management.FeatureToPolygon(
        in_features=qinshi_border,
        out_feature_class=qinshi_split_res,
        cluster_tolerance=None,
        attributes="ATTRIBUTES",
        label_features=None
    )

    arcpy.AddMessage("合并拆分与未拆分单元")
    qinshi_merge_res = f"{county_name}_合并结果"
    arcpy.management.Merge(
        inputs=f"{qinshi_split_res};{not_split_aim}",
        output=qinshi_merge_res,
        field_mappings=None,
        add_source="NO_SOURCE_INFO",
        field_match_mode="AUTOMATIC"
    )

    arcpy.AddMessage("按原边界裁剪")
    qinshi_unit_res = f"{county_name}_未消除单元结果"
    arcpy.analysis.Clip(
        in_features=qinshi_merge_res,
        clip_features=first_unit,
        out_feature_class=qinshi_unit_res,
        cluster_tolerance=None
    )

    arcpy.AddMessage("小面积图斑消除")
    qinshi_unit_res_clean = f"{county_name}_小面积图斑消除"
    arcpy.MakeFeatureLayer_management(
        in_features=qinshi_unit_res,  # 输入矢量数据
        out_layer=f"{qinshi_unit_res}_Layer"  # 输出临时图层名称
    )
    arcpy.management.SelectLayerByAttribute(
        in_layer_or_view=f"{qinshi_unit_res}_Layer",
        selection_type="NEW_SELECTION",
        where_clause="Shape_Area < 5000",
        invert_where_clause=None
    )
    arcpy.management.Eliminate(
        in_features=f"{qinshi_unit_res}_Layer",
        out_feature_class=output_unit,
        selection="AREA",
        ex_where_clause="",
        ex_features=None
    )

    arcpy.AddMessage("评价单元拆分完成")

