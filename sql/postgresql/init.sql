do $$
declare
    ai_buddy_group_menu_id bigint;
begin
    insert into sys_menu (title, name, path, sort, icon, type, component, perms, status, display, cache, link, remark, parent_id, created_time, updated_time)
    values ('ai-buddy-group.menu', 'AIBuddyGroupManage', '/plugins/ai-buddy-group', 13, 'material-symbols:group-outline', 1, '/plugins/ai-buddy-group/views/index', 'ai:group:list', 1, 1, 1, '', null, null, now(), null)
    returning id into ai_buddy_group_menu_id;

    insert into sys_menu (title, name, path, sort, icon, type, component, perms, status, display, cache, link, remark, parent_id, created_time, updated_time)
    values
    ('新增分组', 'AddAIBuddyGroup', null, 0, null, 2, null, 'ai:group:add', 1, 0, 1, '', null, ai_buddy_group_menu_id, now(), null),
    ('修改分组', 'EditAIBuddyGroup', null, 0, null, 2, null, 'ai:group:edit', 1, 0, 1, '', null, ai_buddy_group_menu_id, now(), null),
    ('删除分组', 'DeleteAIBuddyGroup', null, 0, null, 2, null, 'ai:group:del', 1, 0, 1, '', null, ai_buddy_group_menu_id, now(), null);
end $$;

select setval(
    pg_get_serial_sequence('sys_menu', 'id'),
    coalesce((select id from sys_menu where id > 0 order by id desc limit 1), 0) + 1,
    false
);
