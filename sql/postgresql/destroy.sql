delete from sys_menu
where name in (
    'AddAIBuddyGroup',
    'EditAIBuddyGroup',
    'DeleteAIBuddyGroup',
    'AIBuddyGroupManage'
);

drop table if exists ai_buddy_group_user;
drop table if exists ai_buddy_group_resource;
drop table if exists ai_buddy_group;

select setval(
    pg_get_serial_sequence('sys_menu', 'id'),
    coalesce((select id from sys_menu where id > 0 order by id desc limit 1), 0) + 1,
    false
);
