EXEC sp_spaceused;
GO
SELECT name FROM msdb.dbo.sysjobs;
GO
SELECT name FROM sys.servers WHERE is_linked = 1;
GO
SELECT name FROM sys.assemblies WHERE is_user_defined = 1;
GO
SELECT DISTINCT referenced_database_name, referenced_entity_name FROM sys.sql_expression_dependencies WHERE referenced_database_name IS NOT NULL;
GO
SELECT OBJECT_NAME(object_id) FROM sys.sql_modules WHERE definition LIKE '%xp_cmdshell%';
GO
